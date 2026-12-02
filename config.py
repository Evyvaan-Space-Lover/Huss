import os
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("HACKCLUB_API_KEY")
BASE_URL = os.getenv("HACKCLUB_BASE_URL")
MODEL = os.getenv("HUSS_MODEL")

if not API_KEY:
    raise ValueError("HACKCLUB_API_KEY is missing")