from __future__ import annotations
import logging
import threading
from datetime import datetime, timezone

from backend.database import SessionLocal
from backend.models import Analytics, Comment, Video
from backend.services import sentiment, summarizer, rag, transcript as transcript_svc

logger = logging.getLogger(__name__)

# In-memory status tracker keyed by video_id
# Values: "pending" | "running:<step>" | "done" | "failed:<message>"
_status: dict[int, str] = {}

# Videos with an analysis queued or running. Guards against duplicate concurrent runs.
_running: set[int] = set()
_running_lock = threading.Lock()


def claim(video_id: int) -> bool:
    """Reserve the right to analyse a video. Returns False if a run is already queued/running.

    Whoever claims must make sure run_analysis() executes (it releases the claim when done),
    or call release() themselves if they abandon the run.
    """
    with _running_lock:
        if video_id in _running:
            return False
        _running.add(video_id)
        _status[video_id] = "pending"
        return True


def release(video_id: int) -> None:
    with _running_lock:
        _running.discard(video_id)


def is_running(video_id: int) -> bool:
    with _running_lock:
        return video_id in _running


def get_status(video_id: int) -> str:
    return _status.get(video_id, "unknown")


def run_analysis(video_id: int) -> None:
    """Run the pipeline for a video previously claimed with claim(); releases the claim at the end."""
    _status[video_id] = "running:loading comments"
    db = SessionLocal()
    index_built = False
    try:
        video = db.query(Video).filter(Video.id == video_id).first()
        if not video:
            _status[video_id] = "failed:video not found"
            logger.error(f"run_analysis: video {video_id} not found")
            return

        comments = db.query(Comment).filter(Comment.video_id == video_id).all()
        if not comments:
            _status[video_id] = "failed:no comments found"
            logger.warning(f"run_analysis: no comments for video {video_id}")
            return

        texts = [c.text for c in comments]
        logger.info(f"[{video_id}] Starting analysis on {len(texts)} comments")

        # --- Transcript (first — provides context for everything downstream) ---
        _status[video_id] = "running:fetching transcript"
        logger.info(f"[analysis] video={video_id} step=transcript")
        transcript_text = transcript_svc.fetch_transcript(video.yt_video_id)

        transcript_summary = ""
        transcript_pos = 0.0
        transcript_neg = 0.0
        transcript_neu = 0.0

        if transcript_text:
            logger.info(f"[analysis] video={video_id} transcript fetched chars={len(transcript_text)}")
            transcript_summary = summarizer.summarize_long(transcript_text)
            logger.info(f"[analysis] video={video_id} transcript summarized chars={len(transcript_summary)} preview={transcript_summary[:120]!r}")
            chunks = transcript_svc.chunk_text(transcript_text)
            chunk_sentiments = sentiment.classify_comments(chunks)
            chunk_labels = [s["label"] for s in chunk_sentiments]
            n = len(chunk_labels)
            transcript_pos = round(chunk_labels.count("POSITIVE") / n * 100, 1)
            transcript_neg = round(chunk_labels.count("NEGATIVE") / n * 100, 1)
            transcript_neu = round(100 - transcript_pos - transcript_neg, 1)
            logger.info(f"[analysis] video={video_id} step=transcript done pos={transcript_pos}% neg={transcript_neg}%")
        else:
            logger.info(f"[analysis] video={video_id} step=transcript skipped (no captions) — transcript context will be empty")

        # --- Comment Sentiment (classified with awareness of transcript context) ---
        _status[video_id] = "running:sentiment analysis"
        logger.info(f"[analysis] video={video_id} step=sentiment comments={len(texts)} using_transcript={'yes' if transcript_summary else 'no'}")
        sentiments = sentiment.classify_comments(texts, transcript_context=transcript_summary)
        for comment, s in zip(comments, sentiments):
            comment.sentiment = s["label"]
            comment.sentiment_score = s["score"]
        # No flush here — commit everything at the end to avoid SQLite write-lock contention

        labels = [s["label"] for s in sentiments]
        total = len(labels)
        pos_pct = round(labels.count("POSITIVE") / total * 100, 1)
        neg_pct = round(labels.count("NEGATIVE") / total * 100, 1)
        neu_pct = round(100 - pos_pct - neg_pct, 1)
        logger.info(f"[analysis] video={video_id} step=sentiment done pos={pos_pct}% neg={neg_pct}%")

        # --- Comment Summarisation ---
        _status[video_id] = "running:summarising comments"
        logger.info(f"[analysis] video={video_id} step=summarisation using_transcript={'yes' if transcript_summary else 'no'}")
        if transcript_summary:
            summary = rag.contextual_summarize(texts, transcript_summary)
            if summary:
                logger.info(f"[analysis] video={video_id} summarisation used Mistral+transcript")
            else:
                summary = summarizer.summarize(texts)
                logger.info(f"[analysis] video={video_id} summarisation fell back to DistilBART (no transcript context)")
        else:
            summary = summarizer.summarize(texts)
            logger.info(f"[analysis] video={video_id} summarisation used DistilBART (no transcript available)")
        logger.info(f"[analysis] video={video_id} step=summarisation done")

        # --- Contextual Sentiment Interpretation ---
        _status[video_id] = "running:interpreting sentiment"
        logger.info(f"[analysis] video={video_id} step=contextual_sentiment using_transcript={'yes' if transcript_summary else 'no'}")
        contextual_sentiment_text = rag.interpret_sentiment(
            pos_pct, neg_pct, neu_pct, transcript_summary, summary
        )
        logger.info(f"[analysis] video={video_id} step=contextual_sentiment done produced={bool(contextual_sentiment_text)}")

        # --- Recommendations ---
        _status[video_id] = "running:generating recommendations"
        logger.info(f"[analysis] video={video_id} step=recommendations")
        recommendations = rag.generate_recommendations(summary, transcript_summary)
        logger.info(f"[analysis] video={video_id} step=recommendations done")

        # --- FAISS index ---
        _status[video_id] = "running:building search index"
        logger.info(f"[analysis] video={video_id} step=faiss")
        index_path = rag.build_index(video_id, texts)
        index_built = True
        logger.info(f"[analysis] video={video_id} step=faiss done path={index_path}")

        # --- Persist analytics ---
        existing = db.query(Analytics).filter(Analytics.video_id == video_id).first()
        if existing:
            a = existing
        else:
            a = Analytics(video_id=video_id)
            db.add(a)

        a.positive_pct = pos_pct
        a.negative_pct = neg_pct
        a.neutral_pct = neu_pct
        a.summary_text = summary
        a.recommendations = recommendations
        a.faiss_index_path = index_path
        a.computed_at = datetime.now(timezone.utc)
        a.transcript_summary = transcript_summary
        a.transcript_pos_pct = transcript_pos
        a.transcript_neg_pct = transcript_neg
        a.transcript_neu_pct = transcript_neu
        a.contextual_sentiment_text = contextual_sentiment_text

        db.commit()
        _status[video_id] = "done"
        logger.info(f"[{video_id}] Analysis complete: pos={pos_pct}% neg={neg_pct}% neu={neu_pct}%")
        logger.info(f"[analysis] video={video_id} COMPLETE")

    except Exception as exc:
        _status[video_id] = f"failed:{exc}"
        logger.exception(f"run_analysis failed for video {video_id}")
        logger.info(f"[analysis] video={video_id} FAILED: {exc}")
        db.rollback()
        if index_built:
            # Index was rebuilt but its analytics were never saved: don't serve it
            rag.delete_index(video_id)
            try:
                stale = db.query(Analytics).filter(Analytics.video_id == video_id).first()
                if stale:
                    stale.faiss_index_path = None
                    db.commit()
            except Exception:
                logger.exception("Could not clear index path for video %s", video_id)
                db.rollback()
    finally:
        db.close()
        release(video_id)
