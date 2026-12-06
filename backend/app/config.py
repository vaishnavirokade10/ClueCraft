"""Settings loaded from environment / .env (never exposed to the frontend)."""
import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT_DIR / ".env")
except Exception:  # python-dotenv missing: tiny fallback parser
    env_file = ROOT_DIR / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _int(name, default):
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


class Settings:
    DATABASE_URL = os.getenv("DATABASE_URL", "mysql+pymysql://root:@localhost:3306/learnmate_ai?charset=utf8mb4")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    GEMINI_TIMEOUT = _int("GEMINI_TIMEOUT_SECONDS", 60)
    MAX_CODE_CHARS = _int("MAX_CODE_CHARS", 8000)
    MAX_CHAT_CHARS = _int("MAX_CHAT_CHARS", 1500)
    MAX_HINTS = 3
    # Optional secure execution service (Judge0). Leave empty to disable Run Code.
    JUDGE0_URL = os.getenv("JUDGE0_URL", "").strip().rstrip("/")
    JUDGE0_API_KEY = os.getenv("JUDGE0_API_KEY", "").strip()
    CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000").split(",") if o.strip()]
    FRONTEND_DIR = ROOT_DIR / "frontend"


settings = Settings()
