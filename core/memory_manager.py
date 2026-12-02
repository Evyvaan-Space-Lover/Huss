from core.memory import Memory
from openai import OpenAI
from config import API_KEY, BASE_URL, MODEL
import json


class MemoryManager:
    def __init__(self):
        self.memory = Memory()
        self.client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

    def extract(self, messages):
        response = self.client.chat.completions.create(model=MODEL,
            messages=[
                {
                    "role": "system",
                    "content": """
Extract useful long-term memories from the conversation.

Look for:
- User preferences
- Ongoing projects
- Important decisions
- Stable facts that will help future conversations

Ignore:
- Temporary questions
- Casual conversation
- Sensitive personal information
- Information that is uncertain

Return ONLY valid JSON in this format:
[
  {"category": "preference", "content": "Example memory"}
]

If nothing is worth remembering, return [].
"""
                },
                {
                    "role": "user",
                    "content": json.dumps(messages)
                }
            ],
            temperature=0.2
        )

        try:
            extracted = json.loads(response.choices[0].message.content)

            if not isinstance(extracted, list):
                return

            for item in extracted:
                if not isinstance(item, dict):
                    continue

                category = item.get("category")
                content = item.get("content")

                if (
                    isinstance(category, str)
                    and isinstance(content, str)
                    and category.strip()
                    and content.strip()
                    and len(content) <= 1000
                ):
                    self.memory.remember(category, content)

        except (json.JSONDecodeError, TypeError):
            return