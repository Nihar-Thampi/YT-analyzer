from __future__ import annotations
import json
import logging
import re
from backend.services import rag as _rag_module

logger = logging.getLogger(__name__)


def detect_sarcasm(
    comments: list[str],
    video_description: str,
    transcript_context: str = "",
) -> tuple[list[int], float, str]:
    """
    Returns (sarcastic_indices, sarcasm_pct, analysis_text).
    Uses Mistral 7B with a structured prompt.
    transcript_context is the distilBART summary of the video transcript (optional).
    """
    if not comments:
        return [], 0.0, "No comments to analyse."

    pipe = _rag_module._get_mistral()

    # Sample up to 50 comments to keep context manageable
    sample_size = min(50, len(comments))
    sample = comments[:sample_size]
    numbered = "\n".join(f"{i}: {t[:200]}" for i, t in enumerate(sample))

    context_block = f"Video description: {video_description[:400]}"
    if transcript_context:
        context_block += f"\nVideo transcript summary: {transcript_context[:400]}"

    prompt = (
        f"[INST] You are a sarcasm detection assistant.\n"
        f"{context_block}\n\n"
        f"Below are viewer comments (index: text). "
        f"Identify which are sarcastic given the video context. "
        f"Reply ONLY with valid JSON: {{\"sarcastic_indices\": [list of ints], \"explanation\": \"brief summary\"}}\n\n"
        f"{numbered} [/INST]"
    )

    try:
        output = pipe(prompt, max_new_tokens=300, do_sample=False)[0]["generated_text"]
        # Extract JSON from the response
        json_match = re.search(r"\{.*\}", output, re.DOTALL)
        if json_match:
            data = json.loads(json_match.group())
            indices = [i for i in data.get("sarcastic_indices", []) if isinstance(i, int) and 0 <= i < sample_size]
            explanation = data.get("explanation", "")
            pct = round(len(indices) / sample_size * 100, 1)
            return indices, pct, explanation
    except Exception as e:
        logger.warning(f"Sarcasm detection failed: {e}")

    return [], 0.0, "Sarcasm analysis unavailable."
