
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

    # These checks are deliberately conservative. Memory should not
    # retain contact details, identifying information, or sensitive
    # personal information.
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
            r"\b(?:i am|i'm|my age is)\s+\d{1,2}\s*"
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
            text.strip().lower()
        )

    def parse_response(self, content):
        return parse_json_payload(content, list)

    def is_safe_memory(self, content):
        if not isinstance(content, str):
            return False

        content = content.strip()

        if not content or len(content) > 500:
            return False

        if len(content.split()) < 3:
            return False

        if any(
            pattern.search(content)
            for pattern in self.PRIVATE_PATTERNS
        ):
            return False

        return True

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

Extract useful, explicit, long-term information.

Allowed categories:
- preference
- project
- decision

STRICT RULES:
- Only extract information explicitly stated by the user.
- Never infer or invent facts.
- Never save names, identity claims, age, address,
  school, contact details, or sensitive personal information.
- Do not save health, medical, religious, political,
  sexual, or criminal-history information.
- Ignore temporary questions and casual conversation.
- Ignore assistant messages and assumptions.
- Do not save temporary moods or passing circumstances.
- Keep memories short and specific.
- Avoid duplicates.

Return ONLY valid JSON:
[
    {"category": "preference", "content": "Example"}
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
                max_tokens=400,
            )

            content = (
                response.choices[0].message.content or "[]"
            )

            extracted = self.parse_response(content)

            existing = {
                self.normalize(memory["content"])
                for memory in self.memory.recall(limit=1000)
            }

            saved = 0

            for item in extracted:
                if not isinstance(item, dict):
                    continue

                category = item.get("category")
                memory_content = item.get("content")

                if not isinstance(category, str):
                    continue

                if not isinstance(memory_content, str):
                    continue

                category = category.strip().lower()
                memory_content = memory_content.strip()

                if category not in self.ALLOWED_CATEGORIES:
                    continue

                if not self.is_safe_memory(memory_content):
                    continue

                normalized = self.normalize(memory_content)

                if normalized in existing:
                    continue

                self.memory.remember(category, memory_content)
                existing.add(normalized)
                saved += 1

            if saved:
                print(
                    f"Huss memory: saved {saved} new memories."
                )

            return saved

        except QuotaExhausted as error:
            print(
                "Huss memory extraction skipped:",
                str(error)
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
                repr(error)
            )

            return 0
