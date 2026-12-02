
from core.memory import Memory
from openai import OpenAI
from config import API_KEY, BASE_URL, MODEL
import json
import re


class MemoryManager:
    ALLOWED_CATEGORIES = {
        "preference",
        "project",
        "decision"
    }

    def __init__(self):
        self.memory = Memory()
        self.client = OpenAI(
            api_key=API_KEY,
            base_url=BASE_URL,
            timeout=30.0
        )

    def normalize(self, text):
        return re.sub(r"\s+", " ", text.strip().lower())

    def extract(self, messages):
        
        user_messages = [
            message for message in messages
            if message.get("role") == "user"
        ]

        if not user_messages:
            return

        response = self.client.chat.completions.create(
            model=MODEL,
            messages=[
                {
                    "role": "system",
                    "content": """
You are Huss's memory extraction system.

Extract only useful, explicit, long-term information.

Allowed categories:
- preference: persistent user preferences
- project: important details about ongoing projects
- decision: decisions the user has made about projects

STRICT RULES:
- Only extract information explicitly stated by the user.
- Never infer facts.
- Never invent information.
- Never save names, identity claims, age, address,
  school, contact details, or sensitive personal information.
- Ignore temporary questions and casual conversation.
- Ignore assistant messages and assistant assumptions.
- Do not save contradictory or uncertain information.
- Keep each memory short and specific.
- Avoid repeating information already present in the conversation.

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
                        ensure_ascii=False
                    )
                }
            ],
            temperature=0.1,
            max_tokens=400
        )

        try:
            content = response.choices[0].message.content

            extracted = json.loads(content)

            if not isinstance(extracted, list):
                return

            existing = {
                self.normalize(memory["content"])
                for memory in self.memory.recall(limit=1000)
            }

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

        except (json.JSONDecodeError, TypeError, AttributeError):
            print("Memory extraction returned invalid data.")
            return

        except Exception as error:
            print("Memory extraction failed:", repr(error))
            return
