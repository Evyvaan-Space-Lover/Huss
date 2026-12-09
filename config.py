import os
from pathlib import Path
from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parent
APP_DATA_DIR = Path(os.getenv("APPDATA", Path.home())) / "Huss"

APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
load_dotenv(APP_DATA_DIR / ".env")
load_dotenv(PROJECT_DIR / ".env", override=False)

DATA_DIR = APP_DATA_DIR / "data"
WORKSPACE_DIR = Path(os.getenv("HUSS_WORKSPACE", APP_DATA_DIR / "workspace")).expanduser().resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)
WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)

API_KEY = os.getenv("HACKCLUB_API_KEY")
BASE_URL = os.getenv("HACKCLUB_BASE_URL", "https://ai.hackclub.com/proxy/v1")

CHAT_MODEL = os.getenv("HUSS_CHAT_MODEL", "openai/gpt-5.4")
PLANNER_MODEL = os.getenv("HUSS_PLANNER_MODEL", "openai/gpt-5.4")
CODE_MODEL = os.getenv("HUSS_CODE_MODEL", "openai/gpt-5.3-codex")
MEMORY_MODEL = os.getenv("HUSS_MEMORY_MODEL", "google/gemini-3.5-flash-lite")
ROUTER_MODEL = os.getenv("HUSS_ROUTER_MODEL", "google/gemini-4-hydrogen")

if not API_KEY:
    raise ValueError("HACKCLUB_API_KEY is missing. Space will not give his key bruh. Run Huss Setup first amigo.")