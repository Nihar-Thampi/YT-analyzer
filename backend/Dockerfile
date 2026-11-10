# YT Analyzer API (FastAPI). Built from the project root: docker build -f backend/Dockerfile .
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# CPU build of PyTorch by default (Docker on macOS has no GPU). For an NVIDIA GPU on
# Windows, docker-compose.gpu.yml builds with the CUDA wheels instead.
ARG TORCH_INDEX=https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install --index-url "$TORCH_INDEX" torch \
 && pip install -r requirements.txt

COPY backend ./backend

# backend/data (database and FAISS indexes) and config.ini are mounted from the project folder.
EXPOSE 8000
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
