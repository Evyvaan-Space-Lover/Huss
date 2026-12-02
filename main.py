import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from core.ai import HussAI
from core.memory_manager import MemoryManager

BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"

app = FastAPI(title="Huss")

ai = HussAI()
memory_manager = MemoryManager()

app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


class ChatMessage(BaseModel):
    role: str
    content: str = Field(min_length=1, max_length=12000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=30)


@app.get("/")
def home():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/api/health")
def health():
    return {"status": "online", "name": "Huss"}


def save_memories(messages, completed):
    if not completed["done"]:
        return

    try:
        memory_manager.extract(messages)
    except Exception as error:
        print("Memory extraction failed:", repr(error))


@app.post("/api/chat")
def chat(
    request: ChatRequest,
    background_tasks: BackgroundTasks
):
    messages = []

    for message in request.messages:
        if message.role not in ("user", "assistant"):
            raise HTTPException(
                status_code=400,
                detail="Invalid message role"
            )

        messages.append({
            "role": message.role,
            "content": message.content
        })

    conversation_for_memory = list(messages)
    completed = {"done": False}

    def generate():
        reply_parts = []

        try:
            for token in ai.stream(messages):
                reply_parts.append(token)

                yield (
                    "data: "
                    + json.dumps(
                        {"token": token},
                        ensure_ascii=False
                    )
                    + "\n\n"
                )

            answer = "".join(reply_parts)

            if answer:
                conversation_for_memory.append({
                    "role": "assistant",
                    "content": answer
                })

                completed["done"] = True

            yield "data: [DONE]\n\n"

        except Exception as error:
            print("Huss streaming error:", repr(error))

            yield (
                "data: "
                + json.dumps({
                    "error": "Huss encountered an AI provider error."
                })
                + "\n\n"
            )

    background_tasks.add_task(
        save_memories,
        conversation_for_memory,
        completed
    )

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        },
        background=background_tasks
    )
