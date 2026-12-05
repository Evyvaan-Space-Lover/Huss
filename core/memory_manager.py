import json
import re

from openai import OpenAI

from core.memory import Memory
from core.quota import (ensure_ai_available,is_quota_error,mark_quota_exhausted,QuotaExhausted,)
from config import API_KEY, BASE_URL, MEMORY_MODEL


class MemoryManager:
    ALLOWED_CATEGORIES = {"preference","project","decision",}

    def __init__(self):
        self.memory = Memory()

        self.client = OpenAI(api_key=API_KEY, base_url=BASE_URL,timeout=30.0,max_retries=0,
        )

    def normalize(self, text):
        return re.sub(
            r"\s+",
            " ",
            text.strip().lower()
        )
    
    def parse_response(self, content):
      raw = (content or "").strip()
    
      raw = re.sub(
          r"```(?:json)?",
          "",
          raw,
          flags=re.IGNORECASE
      ).replace("```", "").strip()
    
      decoder = json.JSONDecoder()
    
      for index, char in enumerate(raw):
          if char != "[":
              continue
    
          try:
              result, _ = decoder.raw_decode(raw[index:])
          except json.JSONDecodeError:
              continue
    
          if isinstance(result, list):
              return result
    
      raise ValueError("Memory response did not contain a valid JSON list.")

    def extract(self, messages):
        if not isinstance(messages, list):
            return

        user_messages = [
            message
            for message in messages
            if isinstance(message, dict)
            and message.get("role") == "user"
            and isinstance(message.get("content"), str)
            and message["content"].strip()
        ]

        if not user_messages:
            return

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
- Ignore temporary questions and casual conversation.
- Ignore assistant messages and assumptions.
- Do not save contradictory or uncertain information.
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
                content = item.get("content")

                if not isinstance(category, str):
                    continue

                if not isinstance(content, str):
                    continue

                category = category.strip().lower()
                content = content.strip()

                if category not in self.ALLOWED_CATEGORIES:
                    continue

                if not content or len(content) > 500:
                    continue

                normalized = self.normalize(content)

                if normalized in existing:
                    continue

                self.memory.remember(category, content)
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
