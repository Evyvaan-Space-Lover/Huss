from openai import OpenAI

from config import API_KEY, BASE_URL
from core.memory import Memory
from core.router import ModelRouter
from core.tools import ToolRegistry
from core.quota import (ensure_ai_available, is_quota_error, mark_quota_exhausted,)
from core.personality import build_personality_message


class HussAI:
    def __init__(self):
        self.client = OpenAI(
            api_key=API_KEY,
            base_url=BASE_URL,
            timeout=60.0,
            max_retries=2,
        )

        self.memory = Memory()
        self.router = ModelRouter()
        self.tools = ToolRegistry()

    def stream(self, messages, task_context=None):
        ensure_ai_available()

        selected_model = self.router.route(messages)

        ensure_ai_available()

        print(f"Huss selected model: {selected_model}")


        latest_user_message = next(
          (
              message["content"]
              for message in reversed(messages)
              if message.get("role") == "user"
          ),"",)
        
        memories = self.memory.recall(limit=10,query=latest_user_message,)

        memory_context = "\n".join(
    (
        f"- [{memory['category']}] {memory['content']}"
        + (
            f" (User's original statement: "
            f"{memory['source_quote']})"
            if memory.get("source_quote")
            else ""
        )
    )
    for memory in memories
        )

        capabilities = self.tools.available_tools()

        import json

        capabilities = json.dumps(capabilities, ensure_ascii=False, indent=2,)

        task_context = task_context or []

        task_history = "\n\n".join(
            (
                f"Task #{task['id']}: {task['title']}\n"
                f"Created: {task['created_at']}\n"
                f"Recorded result:\n{task['result']}"
            )
            for task in task_context
        )

        if not task_history:
            task_history = (
                "No relevant completed tasks were retrieved."
            )

        system_message = build_personality_message(
            capabilities=capabilities,
            task_history=task_history,
            memory_context=memory_context,
        )

        stream = None

        try:
            ensure_ai_available()

            stream = self.client.chat.completions.create(
                model=selected_model,
                messages=[system_message] + messages,
                temperature=0.8,
                max_tokens=900,
                stream=True,
            )

            for chunk in stream:
                if not chunk.choices:
                    continue

                token = chunk.choices[0].delta.content

                if token:
                    yield token

        except Exception as error:
            if is_quota_error(error):
                mark_quota_exhausted(error)

            raise

        finally:
            if stream is not None:
                stream.close()
