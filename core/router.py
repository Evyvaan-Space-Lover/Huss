import json
import os
import re
import time

from openai import OpenAI

from config import (API_KEY,BASE_URL, CHAT_MODEL,PLANNER_MODEL,CODE_MODEL,MEMORY_MODEL,)


from core.quota import (ensure_ai_available, is_quota_error,mark_quota_exhausted,quota_blocked,)

class ModelRouter:
    def __init__(self):
        self.routes = {
            "chat": CHAT_MODEL,
            "planning": PLANNER_MODEL,
            "coding": CODE_MODEL,}

        # Use an existing lightweight Hack Club model for classification.
        self.classifier_model = os.getenv("HUSS_ROUTER_MODEL",MEMORY_MODEL)

        self.timeout = float( os.getenv("HUSS_ROUTER_TIMEOUT", "12"))

        self.min_confidence = float(os.getenv("HUSS_ROUTER_MIN_CONFIDENCE", "0.55"))


        self.client = OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=self.timeout,max_retries=1)

      
        self.last_decision = {}
        self.cache = {}

        self.code_patterns = [
            r"\b(write|create|build|implement|debug|fix|edit|modify)\b.{0,45}\b(code|script|function|class|program|api|file|bug)\b",
            r"\b(python|javascript|typescript|html|css|sql|java|rust|c\+\+)\b",
            r"\b(traceback|stack trace|syntax error|exception|compiler error)\b",
            r"\b(refactor|unit test|pytest|endpoint|dependency|package)\b",
            r"\b(core|main|router|agent|tools)\.py\b",
        ]

        self.planning_patterns = [
            r"\b(make|create|build|design|prepare|develop)\b.{0,45}\b(plan|roadmap|strategy|architecture|schedule)\b",
            r"\b(plan|roadmap|strategy|architecture)\b",
            r"\b(research|investigate|compare|evaluate|analyse|analyze)\b",
            r"\b(break down|organize|organise|prioritize|prioritise)\b",
            r"\b(feasibility|requirements|project proposal)\b",
        ]

    def _conversation_state(self, messages):
        relevant = []

        for message in messages[-12:]:
            if not isinstance(message, dict):
                continue

            role = message.get("role")
            content = message.get("content", "")

            if role not in ("user", "assistant"):
                continue

            if not isinstance(content, str):
                continue

            content = content.strip()

            if not content:
                continue

            # Ignore internal tool results and agent continuation messages.
            if content.startswith("TOOL RESULT:"):
                continue

            if content.startswith("Continue the original task"):
                continue

            if role == "assistant":
                if '"action": "tool"' in content:
                    continue
                if '"action": "finish"' in content:
                    continue

            relevant.append({
                "role": role,
                "content": content[:1800],
            })

        return relevant[-8:]

    def _cache_key(self, state):
        latest_user = ""

        for message in reversed(state):
            if message["role"] == "user":
                latest_user = message["content"]
                break

        # Agent tool cycles retain the same original user request.
        # Chat requests get a distinct key for each new message.
        normalized = re.sub(r"\s+", " ", latest_user.lower()).strip()

        return normalized[:3000]

    def _local_decision(self, state):
        text = " ".join(
            message["content"]
            for message in state
            if message["role"] == "user"
        ).lower()

        code_score = sum(
            1 for pattern in self.code_patterns
            if re.search(pattern, text)
        )

        planning_score = sum(
            1 for pattern in self.planning_patterns
            if re.search(pattern, text)
        )

        if code_score > planning_score and code_score >= 2:
            return {
                "route": "coding",
                "confidence": 0.90,
                "complexity": "unknown",
                "source": "local",
            }

        if planning_score > code_score and planning_score >= 2:
            return {
                "route": "planning",
                "confidence": 0.90,
                "complexity": "unknown",
                "source": "local",
            }

        return None

    def _parse_json(self, content):
        if not content:
            raise ValueError("Classifier returned an empty response.")

        content = content.strip()

        content = re.sub(
            r"^```(?:json)?\s*|\s*```$",
            "",
            content,
            flags=re.IGNORECASE
        ).strip()

        decoder = json.JSONDecoder()

        for index, char in enumerate(content):
            if char != "{":
                continue

            try:
                result, _ = decoder.raw_decode(content[index:])

                if isinstance(result, dict):
                    return result

            except json.JSONDecodeError:
                continue

        raise ValueError("Classifier did not return valid JSON.")

    def _classify_with_model(self, state):


        ensure_ai_available()


      
        conversation = "\n\n".join(
            f"{message['role'].upper()}: {message['content']}"
            for message in state
        )

        system_prompt = """
You are Huss's request-classification component.

Classify the user's latest request into exactly one route:

chat:
General conversation, explanations, factual questions,
simple questions, casual discussion.

planning:
Research, analysis, project planning, architecture,
multi-step reasoning, strategy, organising objectives.

coding:
Writing, debugging, modifying, reviewing, or explaining
software code, scripts, APIs, programming projects, or
software files.

Also estimate task complexity:
simple, moderate, or complex.

Use the conversation context to understand references such as
"do it", "continue", and "fix that".

Do not classify a request as coding merely because it mentions
a computer, technology, or a programming language.

Return ONLY one JSON object in this exact structure:

{
  "route": "chat",
  "confidence": 0.85,
  "complexity": "moderate",
  "reason": "Short explanation"
}

Confidence must be a number between 0 and 1.
Do not include Markdown fences.
"""

        response = self.client.chat.completions.create(
            model=self.classifier_model,
            messages=[
                {
                    "role": "system",
                    "content": system_prompt,
                },
                {
                    "role": "user",
                    "content": conversation[-7000:],
                },
            ],
            temperature=0,
            max_tokens=150,
        )

        content = response.choices[0].message.content or ""
        result = self._parse_json(content)

        category = result.get("route")
        confidence = float(result.get("confidence", 0))

        if category not in self.routes:
            raise ValueError(
                f"Unknown classifier route: {category}"
            )

        if not 0 <= confidence <= 1:
            raise ValueError("Invalid confidence value.")

        if confidence < self.min_confidence:
            raise ValueError(
                f"Classifier confidence too low: {confidence:.2f}"
            )

        complexity = result.get("complexity", "unknown")

        if complexity not in ("simple", "moderate", "complex"):
            complexity = "unknown"

        return {
            "route": category,
            "confidence": confidence,
            "complexity": complexity,
            "reason": str(result.get("reason", ""))[:250],
            "source": "hackclub-model",
            "classifier_model": self.classifier_model,
        }

    def _remember(self, key, decision):
        self.cache[key] = {
            **decision,
            "cached_at": time.time(),
        }

        # Keep memory bounded.
        if len(self.cache) > 256:
            oldest_key = next(iter(self.cache))
            self.cache.pop(oldest_key, None)

    def route(self, messages):
        state = self._conversation_state(messages)

        if not state:
            self.last_decision = {
                "route": "chat",
                "confidence": 1.0,
                "source": "default",
            }
            return self.routes["chat"]

        key = self._cache_key(state)

        if key in self.cache:
            decision = self.cache[key].copy()
            decision["source"] = "cache"

            self.last_decision = decision

            print(
                "Huss routing cache:",
                decision
            )

            return self.routes[decision["route"]]

        # Obvious coding/planning requests do not need an API call.
        local_decision = self._local_decision(state)

        if local_decision:
            self._remember(key, local_decision)
            self.last_decision = local_decision

            print(
                "Huss local routing:",
                local_decision
            )

            return self.routes[local_decision["route"]]

        # Ambiguous requests use a normal Hack Club AI model.
        try:
            decision = self._classify_with_model(state)

            self._remember(key, decision)
            self.last_decision = decision

            print(
                "Huss model routing:",
                json.dumps(decision, ensure_ascii=False)
            )

            return self.routes[decision["route"]]

        except Exception as error:
            if is_quota_error(error):
                mark_quota_exhausted(error)

            local_decision = self._local_decision(state)

            if local_decision is None:
                local_decision = {
                    "route": "chat",
                    "confidence": 0.50,
                    "complexity": "unknown",
                    "source": "local-fallback",
                }

            local_decision["reason"] = str(error)[:250]

            self._remember(key, local_decision)
            self.last_decision = local_decision

            print(
                "Huss classifier unavailable; "
                "using local fallback:",
                local_decision
            )

            return self.routes[local_decision["route"]]
