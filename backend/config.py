import configparser
import os
import shutil
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent

_config = configparser.ConfigParser()
for config_path in (BACKEND_DIR / "config.ini", PROJECT_ROOT / "config.ini"):
    if config_path.exists():
        _config.read(config_path)
        break


def get(section: str, key: str, fallback: str = "") -> str:
    return os.environ.get(f"{section.upper()}_{key.upper()}") or _config.get(section, key, fallback=fallback)


def _ensure_data_layout() -> Path:
    data_dir = BACKEND_DIR / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    legacy_dir = PROJECT_ROOT / "data"
    if legacy_dir.exists():
        if (legacy_dir / "yt_analyzer.db").exists() and not (data_dir / "yt_analyzer.db").exists():
            shutil.copy2(legacy_dir / "yt_analyzer.db", data_dir / "yt_analyzer.db")
        for suffix in (".db-shm", ".db-wal"):
            src = legacy_dir / f"yt_analyzer.db{suffix}"
            dst = data_dir / f"yt_analyzer.db{suffix}"
            if src.exists() and not dst.exists():
                shutil.copy2(src, dst)

        if legacy_dir / "faiss" in legacy_dir.iterdir() if False else False:
            pass

        src_faiss = legacy_dir / "faiss"
        dst_faiss = data_dir / "faiss"
        if src_faiss.exists() and src_faiss.is_dir() and not dst_faiss.exists():
            shutil.copytree(src_faiss, dst_faiss)

    return data_dir


BASE_DIR = BACKEND_DIR
SECRET_KEY: str = get("App", "secret_key", fallback="change-me-in-config-ini")
ALGORITHM: str = "HS256"
ACCESS_TOKEN_EXPIRE_DAYS: int = 7
DATA_DIR = _ensure_data_layout()
DATABASE_URL: str = f"sqlite:///{DATA_DIR / 'yt_analyzer.db'}"
FAISS_DIR: Path = DATA_DIR / "faiss"
FAISS_DIR.mkdir(parents=True, exist_ok=True)
