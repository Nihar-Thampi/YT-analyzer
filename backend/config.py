import configparser
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

_config = configparser.ConfigParser()
_config.read(BASE_DIR / "config.ini")


def get(section: str, key: str, fallback: str = "") -> str:
    return os.environ.get(f"{section.upper()}_{key.upper()}") or _config.get(section, key, fallback=fallback)


SECRET_KEY: str = get("App", "secret_key", fallback="change-me-in-config-ini")
ALGORITHM: str = "HS256"
ACCESS_TOKEN_EXPIRE_DAYS: int = 7
DATABASE_URL: str = f"sqlite:///{BASE_DIR / 'data' / 'yt_analyzer.db'}"
FAISS_DIR: Path = BASE_DIR / "data" / "faiss"
FAISS_DIR.mkdir(parents=True, exist_ok=True)
