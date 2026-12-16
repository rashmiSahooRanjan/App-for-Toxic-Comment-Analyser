import os
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
APP_ROOT = BACKEND_DIR.parent

load_dotenv(BACKEND_DIR / ".env")

PORT = int(os.getenv("PORT", "8000"))
MONGODB_URI = os.getenv("MONGODB_URI", "")
MONGODB_DB = os.getenv("MONGODB_DB", "toxiccomment")
JWT_SECRET = os.getenv("JWT_SECRET", "dev-only-change-me")
JWT_EXPIRES_DAYS = int(os.getenv("JWT_EXPIRES_DAYS", "7"))
ENVIRONMENT = os.getenv("NODE_ENV", os.getenv("APP_ENV", "development"))

MODEL_PATH = Path(os.getenv("MODEL_PATH", APP_ROOT / "model" / "toxic_comment_model.h5"))
TOKENIZER_PATH = Path(os.getenv("TOKENIZER_PATH", APP_ROOT / "model" / "tokenizer.pkl"))
FRONTEND_DIST_DIR = Path(os.getenv("FRONTEND_DIST_DIR", APP_ROOT / "frontend" / "dist"))

MAX_LEN = int(os.getenv("MAX_LEN", "200"))
MAX_WORDS = int(os.getenv("MAX_WORDS", "60000"))

CLIENT_URLS = [
    origin.strip()
    for origin in os.getenv(
        "CLIENT_URLS",
        "http://localhost:5173,http://127.0.0.1:5173,capacitor://localhost,http://localhost",
    ).split(",")
    if origin.strip()
]

ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
