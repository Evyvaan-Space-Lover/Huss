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
        # TODO: maybe bump timeout if local models hang?
        self.client = OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=60.0, max_retries=2)
        self.memory = Memory()
        self.router = ModelRouter()
        self.tools = ToolRegistry()

    def stream(self, messages, task_context=None):
        ensure_ai_available()
        model = self.router.route(messages)
        print("model chosen:", model)

        # grab last user msg for memory recall
        last_msg = next((m["content"] for m in reversed(messages) if m.get("role") == "user"), "")
        memories = self.memory.recall(limit=10, query=last_msg)
        
        mem_ctx = "\n".join(f"- [{m['category']}] {m['content']}" + (f" (orig: {m['source_quote']})" if m.get("source_quote") else "") for m in memories)
        caps = json.dumps(self.tools.available_tools(), ensure_ascii=False, indent=2)
        
        tasks = task_context or []
        task_hist = "\n\n".join(f"Task #{t['id']}: {t['title']}\nResult:\n{t['result']}" for t in tasks) if tasks else "No tasks."

        sys_msg = build_personality_message(capabilities=caps, task_history=task_hist, memory_context=mem_ctx)

        stream_obj = None
        try:
            ensure_ai_available()
            stream_obj = self.client.chat.completions.create(
                model=model,
                messages=[sys_msg] + messages,
                temperature=0.8,
                max_tokens=900,
                stream=True,
            )
            for chunk in stream_obj:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            if is_quota_error(e): mark_quota_exhausted(e)
            raise
        finally:
            if stream_obj: stream_obj.close()