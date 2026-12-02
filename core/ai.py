from openai import OpenAI

from config import API_KEY, BASE_URL
from core.memory import Memory
from core.router import ModelRouter


class HussAI:
    def __init__(self):
        self.client = OpenAI(api_key=API_KEY, base_url=BASE_URL,timeout=60.0)

        self.memory = Memory()
        self.router = ModelRouter()

    def stream(self, messages):
        selected_model = self.router.route(messages)

        print(f"Huss selected model: {selected_model}")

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
                "Use memories only when relevant. "
                "Never invent memories. "
                "Write clearly and naturally."
            )
        }

        stream = self.client.chat.completions.create(model=selected_model, messages=[system_message] + messages, temperature=0.8, max_tokens=700, stream=True)

        try:
            for chunk in stream:
                if not chunk.choices:
                    continue

                token = chunk.choices[0].delta.content

                if token:
                    yield token

        finally:
            stream.close()
