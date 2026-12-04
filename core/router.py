import json
import os
import re
import urllib.request
import urllib.error

from config import (
    API_KEY,
    BASE_URL,
    CHAT_MODEL,
    PLANNER_MODEL,
    CODE_MODEL,
)


class ModelRouter:
    def __init__(self):
        self.routes = {
            "chat": CHAT_MODEL,
            "planning": PLANNER_MODEL,
            "coding": CODE_MODEL,
        }

        self.jev_model = os.getenv("HUSS_JEV_MODEL", "jev-latest")
        self.timeout = float(os.getenv("HUSS_JEV_TIMEOUT", "8"))
        self.min_confidence = float(
            os.getenv("HUSS_JEV_MIN_CONFIDENCE", "0.55")
        )

        self.last_decision = {}
        self.cache = {}

        self.code_patterns = [
            r"\bwrite code\b",
            r"\bdebug\b",
            r"\bfix (this |the )?(bug|code|error)\b",
            r"\bimplement\b",
            r"\bprogramming\b",
            r"\bpython\b",
            r"\bjavascript\b",
            r"\bhtml\b",
            r"\bcss\b",
            r"\bapi endpoint\b",
            r"\bstack trace\b",
            r"\btraceback\b",
            r"\brefactor\b",
            r"\bfunction\b",
            r"\bclass in\b",
        ]

        self.planning_patterns = [
            r"\bmake a plan\b",
            r"\bcreate a plan\b",
            r"\bplan (out|this|the)\b",
            r"\bbreak (this|it|the task) down\b",
            r"\bstep.by.step\b",
            r"\broadmap\b",
            r"\bproject strategy\b",
            r"\bhow should i build\b",
            r"\borganize this project\b",
            r"\bdesign an architecture\b",
            r"\bresearch\b",
            r"\binvestigate\b",
        ]

    def _conversation_state(self, messages):
        relevant = []

        for message in messages[-15:]:
            if not isinstance(message, dict):
                continue

            role = message.get("role", "")
            content = message.get("content", "")

            if role not in ("user", "assistant"):
                continue

            if not isinstance(content, str):
                continue

            if content.startswith("TOOL RESULT:"):
                continue

            if role == "assistant":
                if '"action": "tool"' in content:
                    continue

            content = content.strip()

            if content:
                relevant.append(
                    f"{role}: {content[:1800]}"
                )

        return "\n\n".join(relevant[-8:])[-7000:]

    def _fallback(self, state):
        text = state.lower()

        for pattern in self.code_patterns:
            if re.search(pattern, text):
                return "coding"

        for pattern in self.planning_patterns:
            if re.search(pattern, text):
                return "planning"

        return "chat"

    def _jev_decision(self, state):
        url = (
            BASE_URL.rstrip("/")
            + "/jev/systemone"
        )

        payload = {
            "model": self.jev_model,
            "state": state,
            "questions": {
                "intent": {
                    "type": "choice",
                    "instructions": (
                        "Determine the primary type of work "
                        "the assistant must perform. Choose "
                        "the most appropriate model route."
                    ),
                    "criteria": {
                        "chat": (
                            "General conversation, explanations, "
                            "simple questions, casual discussion."
                        ),
                        "planning": (
                            "Research, analysis, project planning, "
                            "architecture, multi-step reasoning "
                            "and organising complex objectives."
                        ),
                        "coding": (
                            "Writing, debugging, modifying, "
                            "reviewing or explaining software code."
                        ),
                    },
                },
                "complexity": {
                    "type": "score",
                    "instructions": (
                        "Estimate the reasoning complexity "
                        "required to answer the latest request."
                    ),
                    "criteria": [
                        "Simple",
                        "Moderate",
                        "Complex",
                    ],
                },
            },
        }

        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        with urllib.request.urlopen(
            request,
            timeout=self.timeout,
        ) as response:
            result = json.loads(
                response.read().decode("utf-8")
            )

        answers = result.get("answers", {})
        intent = answers.get("intent", {})
        complexity = answers.get("complexity", {})

        category = intent.get("choice")
        confidence = float(
            intent.get("confidence", 0)
        )

        if category not in self.routes:
            raise ValueError("Jev returned an unknown route.")

        if confidence < self.min_confidence:
            raise ValueError(
                f"Jev confidence too low: {confidence:.2f}"
            )

        return {
            "route": category,
            "confidence": confidence,
            "complexity": complexity.get("score"),
            "jev_version": result.get("model"),
            "source": "jev",
        }

    def route(self, messages):
        if not messages:
            self.last_decision = {
                "route": "chat",
                "source": "default",
            }
            return self.routes["chat"]

        state = self._conversation_state(messages)

        if not state:
            return self.routes["chat"]

        # Reuse recent identical classifications.
        if state in self.cache:
            decision = self.cache[state].copy()
            decision["source"] = "jev-cache"
            self.last_decision = decision
            return self.routes[decision["route"]]

        try:
            decision = self._jev_decision(state)

            self.last_decision = decision

            self.cache[state] = decision.copy()

            # Keep the cache bounded.
            if len(self.cache) > 128:
                self.cache.pop(next(iter(self.cache)))

            print(
                "Huss Jev decision:",
                json.dumps(decision, ensure_ascii=False),
            )

            return self.routes[decision["route"]]

        except Exception as error:
            category = self._fallback(state)

            self.last_decision = {
                "route": category,
                "source": "local-fallback",
                "reason": str(error)[:250],
            }

            print(
                "Jev routing unavailable; "
                f"using fallback: {error}"
            )

            return self.routes[category]
