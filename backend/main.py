import logging
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.database import Base, engine, migrate
from backend.routes import auth, videos, analytics, chat, settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

Base.metadata.create_all(bind=engine)
migrate()

app = FastAPI(title="YT Analyzer API", version="1.0.0")

# Comma-separated list of allowed browser origins, e.g. CORS_ORIGINS=https://app.example.com
_cors_origins = [
    o.strip()
    for o in os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(videos.router)
app.include_router(analytics.router)
app.include_router(chat.router)
app.include_router(settings.router)


@app.get("/health")
def health():
    return {"status": "ok"}
