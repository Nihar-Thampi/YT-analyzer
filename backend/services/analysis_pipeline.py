"""
Background pipeline: runs after a video's comments are stored.
Orchestrates sentiment → summarisation → sarcasm → FAISS index build.
"""
from __future__ import annotations
import logging
from datetime import datetime

from backend.database import SessionLocal
from backend.models import Analytics, Comment, Video
from backend.services import sentiment, summarizer, sarcasm, rag

logger = logging.getLogger(__name__)


def run_analysis(video_id: int) -> None:
    db = SessionLocal()
    try:
        video = db.query(Video).filter(Video.id == video_id).first()
        if not video:
            logger.error(f"run_analysis: video {video_id} not found")
            return

        comments = db.query(Comment).filter(Comment.video_id == video_id).all()
        if not comments:
            logger.warning(f"run_analysis: no comments for video {video_id}")
            return

        texts = [c.text for c in comments]
        logger.info(f"Analysing {len(texts)} comments for video {video_id}…")

        # --- Sentiment ---
        sentiments = sentiment.classify_comments(texts)
        for comment, s in zip(comments, sentiments):
            comment.sentiment = s["label"]
            comment.sentiment_score = s["score"]
        db.flush()

        labels = [s["label"] for s in sentiments]
        total = len(labels)
        pos_pct = round(labels.count("POSITIVE") / total * 100, 1)
        neg_pct = round(labels.count("NEGATIVE") / total * 100, 1)
        neu_pct = round(100 - pos_pct - neg_pct, 1)

        # --- Summarisation ---
        summary = summarizer.summarize(texts)

        # --- Sarcasm ---
        sarcastic_indices, sarcasm_pct, sarcasm_text = sarcasm.detect_sarcasm(texts, video.description)

        # --- Recommendations ---
        recommendations = summarizer.generate_recommendations(summary, sarcasm_text)

        # --- FAISS index ---
        index_path = rag.build_index(video_id, texts)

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
        a.sarcasm_analysis = sarcasm_text
        a.sarcasm_pct = sarcasm_pct
        a.recommendations = recommendations
        a.faiss_index_path = index_path
        a.computed_at = datetime.utcnow()

        db.commit()
        logger.info(f"Analysis complete for video {video_id}: pos={pos_pct}% neg={neg_pct}% neu={neu_pct}%")

    except Exception:
        logger.exception(f"run_analysis failed for video {video_id}")
        db.rollback()
    finally:
        db.close()
