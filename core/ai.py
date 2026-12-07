import json
from openai import OpenAI

from config import API_KEY, BASE_URL
from core.memory import Memory
from core.router import ModelRouter
from core.tools import ToolRegistry
from core.quota import ensure_ai_available, is_quota_error, mark_quota_exhausted
from core.personality import build_personality_message


class HussAI:

  
    def __init__(self):
        self.client = OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=60.0, max_retries=2)
        
  
        self.memory = Memory()
        self.router = ModelRouter()
        self.tools = ToolRegistry()

    def stream(self, messages, task_context=None):
        ensure_ai_available()
        selected_model = self.router.route(messages)
        print(f"Huss selected model: {selected_model}")

        latest_user_message = next((m["content"] for m in reversed(messages) if m.get("role") == "user"), "")
        memories = self.memory.recall(limit=10, query=latest_user_message)

        memory_context = "\n".join(
            f"- [{mem['category']}] {mem['content']}" + (f" (Original: {mem['source_quote']})" if mem.get("source_quote") else "")
            for mem in memories
        )

        capabilities = json.dumps(self.tools.available_tools(), ensure_ascii=False, indent=2)
        
        tasks = task_context or []
        task_history = "\n\n".join(
            f"Task #{t['id']}: {t['title']}\nCreated: {t['created_at']}\nResult:\n{t['result']}" for t in tasks
        ) if tasks else "No relevant completed tasks were retrieved '_'."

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
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content

        except Exception as error:
            if is_quota_error(error):
                mark_quota_exhausted(error)
            raise
        finally:
            if stream is not None:
                stream.close()