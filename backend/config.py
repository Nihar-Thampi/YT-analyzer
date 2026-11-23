import configparser
import logging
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
    override = os.environ.get("YT_ANALYZER_DATA_DIR")
    if override:  # used by tests; skips the legacy-data migration below
        data_dir = Path(override)
        data_dir.mkdir(parents=True, exist_ok=True)
        return data_dir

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

        src_faiss = legacy_dir / "faiss"
        dst_faiss = data_dir / "faiss"
        if src_faiss.exists() and src_faiss.is_dir() and not dst_faiss.exists():
            shutil.copytree(src_faiss, dst_faiss)

    return data_dir


BASE_DIR = BACKEND_DIR


class ConfigError(RuntimeError):
    pass


# Values that ship in docs/examples or are trivially guessable; never accepted as the secret.
_PLACEHOLDER_SECRETS = {
    "change-me-in-config-ini", "your-random-secret-here", "change-me", "changeme",
    "secret", "secret-key", "secretkey", "your-secret-key", "your_secret_key",
    "replace-me", "default", "password", "test", "example",
}
_MIN_SECRET_LENGTH = 16


def validate_secret_key(value: str) -> str:
    value = (value or "").strip()
    how_to = (
        "Set a long random value under [App] secret_key in config.ini or via the APP_SECRET_KEY "
        'environment variable, e.g. generate one with: python -c "import secrets; print(secrets.token_urlsafe(48))"'
    )
    if not value:
        raise ConfigError(f"App secret_key is not set. {how_to}")
    if value.lower() in _PLACEHOLDER_SECRETS or value.lower().startswith(("change-me", "your-")):
        raise ConfigError(f"App secret_key is still a default/placeholder value. {how_to}")
    if len(value) < _MIN_SECRET_LENGTH:
        logging.getLogger(__name__).warning(
            "App secret_key is shorter than %d characters; use a longer random value.", _MIN_SECRET_LENGTH
        )
    return value


SECRET_KEY: str = validate_secret_key(get("App", "secret_key"))
ALGORITHM: str = "HS256"
ACCESS_TOKEN_EXPIRE_DAYS: int = 7
DATA_DIR = _ensure_data_layout()
DATABASE_URL: str = f"sqlite:///{DATA_DIR / 'yt_analyzer.db'}"
FAISS_DIR: Path = DATA_DIR / "faiss"
FAISS_DIR.mkdir(parents=True, exist_ok=True)
