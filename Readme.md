# YouTube Comment Analyzer

An LLM-powered social media analytics platform that collects YouTube comments, runs them through a local AI pipeline, and surfaces insights through an interactive dashboard.

## Screenshots

![Audience overview](docs/screenshots/01-overview.png)

| | |
|---|---|
| <img src="docs/screenshots/02-comments.png" alt="Comments by sentiment"><br><sub>Comments by sentiment</sub> | <img src="docs/screenshots/03-summary.png" alt="Summary and recommendations"><br><sub>Summary and recommendations</sub> |
| <img src="docs/screenshots/04-chat.png" alt="Ask questions about the comments"><br><sub>Ask questions about the comments</sub> | <img src="docs/screenshots/05-login.png" alt="Sign in"><br><sub>Sign in</sub> |

<img src="docs/screenshots/06-mobile-overview.png" alt="Phone" width="300">

Screenshots use demo or dummy data.


## Features

- **Sentiment Analysis** — Classifies every comment as positive, negative, or neutral using SieBERT (RoBERTa-large fine-tuned for sentiment)
- **Comment Summarisation** — Condenses hundreds of comments into a single paragraph using Google's PEGASUS model
- **Sarcasm Detection** — Uses Mistral 7B Instruct with the video's own description as context to identify sarcastic comments and estimate prevalence
- **Creator Recommendations** — Generates actionable bullet-point suggestions for the content creator based on viewer feedback
- **RAG Chatbot** — Ask natural language questions about a video's comments; answers are grounded in semantically retrieved comments via FAISS + Mistral 7B
- **Multi-video Dashboard** — Analyze multiple videos per account, switch between them instantly
- **Per-user Accounts** — JWT-authenticated accounts; each user's videos, keys, and analytics are fully isolated
- **Flexible Data Collection** — YouTube Data API v3 (primary, up to 500 comments); headless Selenium scraping as an optional fallback when the API is unavailable

## Tech Stack

| Layer | Technologies |
|---|---|
| Backend | Python, FastAPI, SQLAlchemy, SQLite |
| Frontend | React, Vite, Recharts |
| AI / NLP | Hugging Face Transformers, SieBERT, PEGASUS, Mistral 7B Instruct |
| Vector Search | FAISS, sentence-transformers (all-MiniLM-L6-v2) |
| Data Collection | YouTube Data API v3, Selenium, BeautifulSoup |
| Auth | JWT (python-jose), bcrypt |

## Project Structure

```
├── backend/
│   ├── main.py                  # FastAPI app entry point
│   ├── models.py                # SQLAlchemy ORM models
│   ├── auth.py                  # JWT + password hashing
│   ├── data/                    # SQLite DB + FAISS indexes (gitignored)
│   ├── routes/                  # API endpoint routers
│   └── services/
│       ├── youtube_api.py       # YouTube Data API client
│       ├── selenium_scraper.py  # Selenium fallback scraper
│       ├── sentiment.py         # SieBERT sentiment pipeline
│       ├── summarizer.py        # PEGASUS summarisation + recommendations
│       ├── sarcasm.py           # Mistral 7B sarcasm detection
│       ├── embedder.py          # Sentence-transformer embeddings
│       ├── rag.py               # FAISS index + Mistral 7B Q&A
│       └── analysis_pipeline.py # Background job orchestrator
├── frontend/
│   └── src/
│       ├── components/          # Dashboard, charts, chatbot, settings
│       └── pages/               # Login, register, home
└── config.ini                   # Server secret key
```

## Running with Docker (Windows and macOS)

Docker keeps everything that differs between Windows and macOS (`node_modules`, Python packages, native binaries, downloaded models) inside images and Docker volumes. OneDrive then syncs only source code and data, so an update made on one machine runs on the other after one command. Needs Docker Desktop.

```bash
docker compose up -d --build      # http://localhost:8084 (needs config.ini in this folder)
```

- **Model speed:** Docker on macOS can't use the Apple GPU, so the models run on the CPU. Mistral 7B then needs about 16 GB of memory assigned to Docker and answers slowly. On a Mac, for speed, run the backend natively and only the frontend in Docker: `API_URL=http://host.docker.internal:8000 docker compose -f docker-compose.dev.yml up --build --no-deps frontend`.
- **NVIDIA GPU (Windows):** `docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build`.
- **Data:** `backend/data` (database and FAISS indexes) and `config.ini` are mounted from this folder, synced by OneDrive. Inside Docker SQLite runs without WAL mode, which bind mounts of a synced folder don't support well. Hugging Face models go in the `hf-cache` Docker volume.
- **Selenium fallback:** the image has no Chrome, so comment collection uses the YouTube Data API only.
- **Port:** `YTANALYZER_PORT=9000 docker compose up -d`.
- **After pulling or syncing an update:** run `docker compose up -d --build` again; only the changed layers rebuild.
- **Logs:** `docker compose logs -f backend`. **Stop:** `docker compose down`.
- **Live reload while editing:** `docker compose -f docker-compose.dev.yml up --build`, then open http://localhost:5184. Code changes on either machine reload the running app. The frontend's `node_modules` lives in a Docker volume and is reinstalled only when `package-lock.json` changes.

## Setup

### Prerequisites
- Python 3.10+
- Node.js 18+
- CUDA-capable GPU (recommended — Mistral 7B requires ~14 GB VRAM)

### Backend

```bash
pip install -r requirements.txt
uvicorn backend.main:app --reload
```

The API runs at `http://localhost:8000`. The SQLite database and FAISS indexes are created automatically in `backend/data/` on first run.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The UI runs at `http://localhost:5173` and proxies API calls to the backend.

### Configuration

`config.ini` only needs the server secret for JWT signing:

```ini
[App]
secret_key = your-random-secret-here
```

Your YouTube Data API key is set per-account from the **Settings** page inside the app — it is stored in the database and never shared between users.

## Usage

1. Register an account and log in
2. Go to **Settings** and paste your [YouTube Data API v3](https://console.cloud.google.com/) key
3. Paste any YouTube URL or video ID into the sidebar and click **Analyze**
4. Comments are fetched and the AI pipeline runs in the background (sentiment → summary → sarcasm → FAISS index)
5. Switch between the **Overview**, **Comments**, **Summary**, and **Chat** tabs
6. Click **Reload Analysis** to re-run the pipeline at any time

## API Endpoints

| Method | Path | Description |
|---|---|---|
| POST | `/auth/register` | Create account |
| POST | `/auth/login` | Returns JWT |
| GET | `/videos` | List user's analyzed videos |
| POST | `/videos/add` | Add video by URL or ID |
| GET | `/videos/{id}` | Video detail + all comments |
| GET | `/analytics/{video_id}` | Cached sentiment, summary, sarcasm |
| POST | `/analytics/{video_id}/refresh` | Re-run full analysis pipeline |
| POST | `/chat/{video_id}` | RAG chatbot query |
| GET/PUT | `/settings` | Read or update API key and Selenium toggle |
