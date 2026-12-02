
from openai import OpenAI
from config import API_KEY, BASE_URL, MODEL
from core.memory import Memory


class HussAI:
    def __init__(self):
        self.client = OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=60.0)
        self.memory = Memory()

    def respond(self, messages):
        memories = self.memory.recall(limit=10)

        memory_context = "\n".join(
            f"- [{m['category']}] {m['content']}"
            for m in memories
        )

        system_message = {
            "role": "system",
            "content": (
                "You are Huss, an AI assistant. "
                "You're a little evil.\n\n"
                "PERSISTENT MEMORY:\n"
                f"{memory_context if memory_context else 'No memories stored.'}\n\n"
                "Use these memories when relevant. "
                "Never invent memories."
            )
        }

        response = self.client.chat.completions.create(model=MODEL, messages=[system_message] + messages, temperature=0.8, max_tokens=500)

        return response.choices[0].message.content
