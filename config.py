import os

from dotenv import load_dotenv

load_dotenv()

# Keep the model knobs in one place; future-us has enough mysteries already.
API_KEY = os.getenv("HACKCLUB_API_KEY")
BASE_URL = os.getenv("HACKCLUB_BASE_URL", "https://ai.hackclub.com/proxy/v1")

CHAT_MODEL = os.getenv("HUSS_CHAT_MODEL", "openai/gpt-5.4")
PLANNER_MODEL = os.getenv("HUSS_PLANNER_MODEL", "openai/gpt-5.4")
CODE_MODEL = os.getenv("HUSS_CODE_MODEL", "openai/gpt-5.3-codex")
MEMORY_MODEL = os.getenv("HUSS_MEMORY_MODEL", "google/gemini-3.5-flash-lite")
ROUTER_MODEL = os.getenv("HUSS_ROUTER_MODEL", "google/gemini-4-hydrogen")

if not API_KEY:
    raise ValueError("HACKCLUB_API_KEY is missing")
