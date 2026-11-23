import os

from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker
from backend import crypto
from backend.config import DATABASE_URL

# WAL needs shared memory next to the database file, which Docker Desktop bind mounts of a
# Windows or OneDrive folder don't reliably support; docker-compose sets SQLITE_WAL=0.
_USE_WAL = os.environ.get("SQLITE_WAL", "1") != "0"


def _set_wal(dbapi_conn, _):
    dbapi_conn.execute(f"PRAGMA journal_mode={'WAL' if _USE_WAL else 'DELETE'}")
    dbapi_conn.execute("PRAGMA busy_timeout=10000")

from sqlalchemy import event
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
event.listen(engine, "connect", _set_wal)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def migrate(eng=None):
    """Add columns introduced after the initial schema without dropping existing data."""
    target = eng or engine
    new_cols = [
        ("analytics", "transcript_summary TEXT DEFAULT ''"),
        ("analytics", "transcript_pos_pct REAL DEFAULT 0.0"),
        ("analytics", "transcript_neg_pct REAL DEFAULT 0.0"),
        ("analytics", "transcript_neu_pct REAL DEFAULT 0.0"),
        ("analytics", "contextual_sentiment_text TEXT DEFAULT ''"),
        ("chat_messages", "session_id INTEGER REFERENCES chat_sessions(id)"),
    ]
    with target.connect() as conn:
        for table, col_def in new_cols:
            col_name = col_def.split()[0]
            existing = {r[1] for r in conn.execute(text(f"PRAGMA table_info({table})"))}
            if col_name not in existing:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_def}"))

        # Group chat messages saved before sessions existed into one chat per video
        orphans = conn.execute(text(
            "SELECT video_id, MIN(created_at), MAX(created_at) FROM chat_messages "
            "WHERE session_id IS NULL GROUP BY video_id"
        )).fetchall()
        for video_id, first_at, last_at in orphans:
            first_q = conn.execute(text(
                "SELECT question FROM chat_messages WHERE video_id = :v AND session_id IS NULL "
                "ORDER BY created_at, id LIMIT 1"
            ), {"v": video_id}).scalar()
            session_id = conn.execute(text(
                "INSERT INTO chat_sessions (video_id, title, created_at, updated_at) "
                "VALUES (:v, :t, :c, :u)"
            ), {"v": video_id, "t": chat_title(first_q), "c": first_at, "u": last_at}).lastrowid
            conn.execute(text(
                "UPDATE chat_messages SET session_id = :s WHERE video_id = :v AND session_id IS NULL"
            ), {"s": session_id, "v": video_id})

        # Encrypt API keys stored as plaintext before encryption at rest existed
        rows = conn.execute(text(
            "SELECT id, yt_api_key FROM user_settings WHERE yt_api_key IS NOT NULL AND yt_api_key != ''"
        )).fetchall()
        for row_id, key in rows:
            if not crypto.is_encrypted(key):
                conn.execute(
                    text("UPDATE user_settings SET yt_api_key = :k WHERE id = :i"),
                    {"k": crypto.encrypt(key), "i": row_id},
                )
        conn.commit()


def chat_title(question: str, limit: int = 60) -> str:
    q = " ".join((question or "New chat").split())
    return q if len(q) <= limit else q[: limit - 1].rstrip() + "…"
