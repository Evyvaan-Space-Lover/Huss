
import json
import re
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from core.ai import HussAI
from core.memory_manager import MemoryManager
from core.planner import HussPlanner
from core.tasks import TaskManager
from core.worker import TaskWorker
from core.quota import quota_status


BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"

ai = HussAI()
memory_manager = MemoryManager()
planner = HussPlanner()
tasks = TaskManager()
worker = TaskWorker()


@asynccontextmanager
async def lifespan(app):
    worker.start()
    worker.wake()
    yield
    worker.stop()


app = FastAPI(title="Huss", lifespan=lifespan)

app.mount(
    "/static",
    StaticFiles(directory=str(WEB_DIR)),
    name="static"
)


class ChatMessage(BaseModel):
    role: str
    content: str = Field(min_length=1, max_length=12000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=30)


class PlanRequest(BaseModel):
    task: str = Field(min_length=1, max_length=4000)


class TaskRequest(BaseModel):
    task: str = Field(min_length=1, max_length=4000)
    priority: int = Field(default=50, ge=1, le=100)


TASK_VERBS = (
    "inspect", "list", "summarize", "summarise",
    "analyze", "analyse", "review", "audit", "check",
    "fix", "debug", "create", "build", "implement",
    "write", "generate", "research", "find", "compare",
    "calculate", "organize", "organise", "update",
    "modify", "refactor", "test", "scan", "search",
    "examine", "document", "design", "develop",
    "translate", "convert", "run", "execute",
    "perform", "complete", "carry out", "investigate",
    "verify", "evaluate", "summarise", "summarize"
)

VERB_PATTERN = "|".join(
    re.escape(verb)
    for verb in sorted(TASK_VERBS, key=len, reverse=True)
)

TASK_PATTERNS = [
    rf"^(?:please\s+)?(?:{VERB_PATTERN})\b",
    rf"^(?:can you|could you|would you)\s+(?:please\s+)?(?:{VERB_PATTERN})\b",
    rf"^(?:i need you to|i want you to)\s+(?:{VERB_PATTERN})\b",
    rf"^i(?:'d| would) like you to\s+(?:{VERB_PATTERN})\b",
    rf"^(?:task|directive|execute)\s*:\s*(?:{VERB_PATTERN})\b"
]


def normalize_task_prefix(message):
    text = (message or "").strip()

    # Remove a Markdown heading marker.
    text = re.sub(
        r"^\s{0,3}#{1,6}\s*",
        "",
        text,
        count=1
    )

    # Remove issue/task numbering such as "#28 —".
    text = re.sub(
        r"^\s*#?\d+\s*(?:[-—:.)]\s*)",
        "",
        text,
        count=1
    )

    # Remove common wrappers without changing the task body.
    text = re.sub(
        r"^\s*(?:huss[,!:]?\s*)",
        "",
        text,
        count=1,
        flags=re.IGNORECASE
    )

    return text.strip()


def detect_task_intent(message):
    text = normalize_task_prefix(message)

    if not text:
        return False

    for pattern in TASK_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return True

    return False


def queued_response(task_id):
    message = (
        "I've added that to my task queue. "
        f"Task #{task_id} is now queued for execution."
    )

    yield (
        "data: "
        + json.dumps(
            {"token": message},
            ensure_ascii=False
        )
        + "\n\n"
    )

    yield "data: [DONE]\n\n"


@app.get("/")
def home():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/api/health")
def health():
    return {
        "status": "online",
        "name": "Huss",
        "agent": "online"
    }


@app.post("/api/plan")
def create_plan(request: PlanRequest):
    try:
        return planner.plan(request.task)
    except Exception as error:
        print("Planning error:", repr(error))
        raise HTTPException(
            status_code=502,
            detail="Huss could not create the task plan."
        )


@app.post("/api/tasks")
def create_task(request: TaskRequest):
    try:
        task = tasks.create(
            request.task,
            request.priority
        )

        worker.wake()
        return task

    except Exception as error:
        print("Task creation error:", repr(error))
        raise HTTPException(
            status_code=500,
            detail="Huss could not create the task."
        )


@app.get("/api/tasks")
def list_tasks():
    return {"tasks": tasks.list(limit=50)}


@app.get("/api/tasks/{task_id}")
def get_task(task_id: int):
    task = tasks.get(task_id)

    if not task:
        raise HTTPException(
            status_code=404,
            detail="Task not found."
        )

    return task


@app.post("/api/tasks/{task_id}/retry")
def retry_task(task_id: int):
    try:
        task = tasks.retry(task_id)

        if not task:
            raise HTTPException(
                status_code=404,
                detail="Task not found."
            )

        worker.wake()
        return task

    except ValueError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error)
        )

    except HTTPException:
        raise

    except Exception as error:
        print("Task retry error:", repr(error))
        raise HTTPException(
            status_code=500,
            detail="Huss could not retry this task."
        )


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
                detail="Invalid message role."
            )

        messages.append({
            "role": message.role,
            "content": message.content
        })

    latest_user_message = next(
        (
            message["content"]
            for message in reversed(messages)
            if message["role"] == "user"
        ),
        ""
    )

    if detect_task_intent(latest_user_message):
        try:
            task = tasks.create(
                latest_user_message,
                priority=50
            )

            worker.wake()

            print(
                f"Huss detected a task and queued task #{task['id']}"
            )

            return StreamingResponse(
                queued_response(task["id"]),
                media_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache",
                    "X-Accel-Buffering": "no"
                }
            )

        except Exception as error:
            print("Automatic task creation error:", repr(error))
            raise HTTPException(
                status_code=500,
                detail="Huss could not queue that task."
            )

    conversation_for_memory = list(messages)
    completed = {"done": False}

    def generate():
        reply_parts = []

        try:
            for token in ai.stream(
                messages,
                task_context=tasks.recall_for_chat(
                    latest_user_message
                )
            ):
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


@app.get("/api/quota")
def get_quota():
    return quota_status()
