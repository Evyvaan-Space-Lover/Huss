from pathlib import Path

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from core.ai import HussAI
from core.memory_manager import MemoryManager

#
# python3 -m uvicorn main:app --host 0.0.0.0 --port 8000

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


def save_memories(messages):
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

    try:
        # Generate Huss's response.
        answer = ai.respond(messages)

        # Prepare memory extraction separately.
        conversation_for_memory = messages + [
            {
                "role": "assistant",
                "content": answer
            }
        ]

        # Schedule memory extraction after returning the response.
        background_tasks.add_task(
            save_memories,
            conversation_for_memory
        )

        return {"reply": answer}

    except Exception as error:
        print("Huss AI error:", repr(error))

        raise HTTPException(
            status_code=502,
            detail="Huss could not reach her AI provider."
        )
