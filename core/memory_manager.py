import json
import re

from openai import OpenAI

from core.memory import Memory
from core.quota import (
    ensure_ai_available,
    is_quota_error,
    mark_quota_exhausted,
    QuotaExhausted,
)
from config import API_KEY, BASE_URL, MEMORY_MODEL
from core.json_utils import parse_json_payload


class MemoryManager:
    ALLOWED_CATEGORIES = {
        "preference",
        "project",
        "decision",
    }

    PRIVATE_PATTERNS = [
        re.compile(r"\b[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}\b"),
        re.compile(r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)"),

        re.compile(
            r"\b(?:my name is|i am called|i'm called|"
            r"my full name is|my address is|i live at|"
            r"my phone number is|my email is)\b",
            re.IGNORECASE,
        ),

        re.compile(
            r"\b(?:i am|i'm|im|my age is)\s+\d{1,2}\s*"
            r"(?:years old|yrs old|yo)?\b",
            re.IGNORECASE,
        ),

        re.compile(
            r"\b(?:my school|i attend|i study at|"
            r"my phone|my mobile|my birthday|"
            r"my date of birth|my postcode|my pin code)\b",
            re.IGNORECASE,
        ),

        re.compile(
            r"\b(?:medical diagnosis|medical condition|"
            r"medication|prescription|mental health diagnosis|"
            r"religious belief|political affiliation|"
            r"sexual orientation|criminal record)\b",
            re.IGNORECASE,
        ),
    ]

    def __init__(self):
        self.memory = Memory()

        self.client = OpenAI(
            api_key=API_KEY,
            base_url=BASE_URL,
            timeout=30.0,
            max_retries=1,
        )

    def normalize(self, text):
        return re.sub(
            r"\s+",
            " ",
            text.strip().casefold(),
        )

    def parse_response(self, content):
        return parse_json_payload(content, list)

    def contains_private_information(self, content):
        if not isinstance(content, str):
            return True

        return any(
            pattern.search(content)
            for pattern in self.PRIVATE_PATTERNS
        )

    def is_safe_memory(self, content):
        if not isinstance(content, str):
            return False

        content = content.strip()

        if not content or len(content) > 500:
            return False

        if len(content.split()) < 3:
            return False

        if self.contains_private_information(content):
            return False

        return True

    def is_valid_evidence(self, evidence, user_messages):
        if not isinstance(evidence, str):
            return False

        evidence = evidence.strip()

        if not evidence or len(evidence) > 500:
            return False

        if len(evidence.split()) < 3:
            return False

        if self.contains_private_information(evidence):
            return False

        normalized_evidence = self.normalize(evidence)

        # Evidence must be an exact quotation from a user message.
        for message in user_messages:
            normalized_message = self.normalize(
                message["content"]
            )

            if normalized_evidence in normalized_message:
                return True

        return False

    def extract(self, messages):
        if not isinstance(messages, list):
            return 0

        user_messages = [
            message
            for message in messages
            if isinstance(message, dict)
            and message.get("role") == "user"
            and isinstance(message.get("content"), str)
            and message["content"].strip()
        ]

        if not user_messages:
            return 0

        try:
            ensure_ai_available()

            response = self.client.chat.completions.create(
                model=MEMORY_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": """
You are Huss's memory extraction system.

Extract useful, explicit, long-term information
directly stated by the user.

Allowed categories:
- preference
- project
- decision

STRICT RULES:

- Only extract statements explicitly made by the user.
- Never infer facts from implications or context.
- Never extract facts from assistant messages.
- Do not treat questions, hypotheticals or quoted
  statements from other people as user facts.
- Never save names, identity claims, age, address,
  school, contact details or sensitive personal information.
- Do not save health, medical, religious, political,
  sexual or criminal-history information.
- Ignore temporary questions and casual conversation.
- Ignore temporary moods and passing circumstances.
- Avoid duplicates.
- Keep memories short and specific.

EVIDENCE REQUIREMENT:

Every memory MUST include an exact quotation copied
from one of the user's messages.

The evidence must directly support the memory.
Do not rewrite or paraphrase the evidence.
If you cannot provide exact supporting evidence,
do not extract the memory.

Return ONLY valid JSON in this format:

[
    {
        "category": "preference",
        "content": "The user prefers concise explanations.",
        "evidence": "I prefer concise explanations"
    }
]

Return [] if nothing qualifies.
"""
                    },
                    {
                        "role": "user",
                        "content": json.dumps(
                            user_messages,
                            ensure_ascii=False,
                        ),
                    },
                ],
                temperature=0.1,
                max_tokens=500,
            )

            content = (
                response.choices[0].message.content or "[]"
            )

            extracted = self.parse_response(content)

            existing = {
                self.normalize(memory["content"])
                for memory in self.memory.recall(limit=10000)
            }

            saved = 0

            for item in extracted:
                if not isinstance(item, dict):
                    continue

                category = item.get("category")
                memory_content = item.get("content")
                evidence = item.get("evidence")

                if not isinstance(category, str):
                    continue

                if not isinstance(memory_content, str):
                    continue

                category = category.strip().lower()
                memory_content = memory_content.strip()
                evidence = evidence.strip() if isinstance(
                    evidence, str
                ) else ""

                if category not in self.ALLOWED_CATEGORIES:
                    continue

                if not self.is_safe_memory(memory_content):
                    continue

                if not self.is_valid_evidence(
                    evidence,
                    user_messages,
                ):
                    continue

                normalized = self.normalize(memory_content)

                if normalized in existing:
                    continue

                self.memory.remember(
                    category,
                    memory_content,
                    evidence,
                )

                existing.add(normalized)
                saved += 1

            if saved:
                print(
                    f"Huss memory: saved {saved} "
                    "evidence-backed memories."
                )

            return saved

        except QuotaExhausted as error:
            print(
                "Huss memory extraction skipped:",
                str(error),
            )
            return 0

        except Exception as error:
            if is_quota_error(error):
                mark_quota_exhausted(error)

                print(
                    "Huss memory extraction stopped: "
                    "AI quota exhausted."
                )

                return 0

            print(
                "Memory extraction failed:",
                repr(error),
            )

            return 0
