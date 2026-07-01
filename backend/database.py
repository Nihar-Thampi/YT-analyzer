from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker
from backend.config import DATABASE_URL

def _set_wal(dbapi_conn, _):
    dbapi_conn.execute("PRAGMA journal_mode=WAL")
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
    ]
    with target.connect() as conn:
        for table, col_def in new_cols:
            col_name = col_def.split()[0]
            existing = {r[1] for r in conn.execute(text(f"PRAGMA table_info({table})"))}
            if col_name not in existing:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_def}"))
        conn.commit()
