from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from core.ai import HussAI
from core.memory_manager import MemoryManager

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


@app.post("/api/chat")
def chat(request: ChatRequest):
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
        answer = ai.respond(messages)

        # Include Huss's answer in the memory extraction.
        conversation_for_memory = messages + [
            {"role": "assistant", "content": answer}
        ]

        try:
            memory_manager.extract(conversation_for_memory)
        except Exception as error:
            print("Memory extraction failed:", repr(error))

        return {"reply": answer}

    except Exception as error:
        print("Huss AI error:", repr(error))

        raise HTTPException(
            status_code=502,
            detail="Huss could not reach her AI provider. Check the server terminal."
        )
