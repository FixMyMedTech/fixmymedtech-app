# config.py — every setting comes from the environment, all optional.
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
STORAGE_DIR = Path(os.getenv("STORAGE_DIR") or ROOT / "storage")
DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{STORAGE_DIR / 'parts.db'}"
SECRET = os.getenv("SECRET_KEY", "dev-secret-change-me")
PUBLIC_URL = os.getenv("PUBLIC_URL", "http://localhost:8891").rstrip("/")
# A workspace with this API key is created on start (used to connect the
# Fix My MedTech platform without a manual step).
BOOTSTRAP_KEY = os.getenv("BOOTSTRAP_API_KEY", "").strip()
SIGNUP_OPEN = os.getenv("SIGNUP", "closed").strip().lower() == "open"

IFIXIT_API_URL = os.getenv("IFIXIT_API_URL", "https://www.ifixit.com/api/2.0").rstrip("/")

# Image models. See README, "Plug in your own models".
SEGMENTER = os.getenv("VISION_SEGMENTER", "").strip()    # "claude", a URL, or empty
CLASSIFIER = os.getenv("VISION_CLASSIFIER", "").strip()  # a URL, or empty
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-opus-5-6")

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB") or 25)
