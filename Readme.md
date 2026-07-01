# YouTube Comment Analyzer

An LLM-powered social media analytics platform that collects YouTube comments, runs them through a local AI pipeline, and surfaces insights through an interactive dashboard.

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
