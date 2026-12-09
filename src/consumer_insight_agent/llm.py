"""Optional LLM layer (Claude via the Anthropic API).

The rule-based pipeline is fast, free and explainable, but it only finds what
the taxonomy tells it to look for. The LLM layer reads a sample of reviews and
adds what keywords miss: nuance, unexpected themes, persona descriptions and
ready-to-test hook lines.

Enable with `--llm` and an ANTHROPIC_API_KEY in your environment.
Reviews are PII-scrubbed by the loader before they're sent.
"""

from __future__ import annotations

import json
import os
import re

import pandas as pd

DEFAULT_MODEL = os.getenv("CIA_MODEL", "claude-sonnet-5-5")

PROMPT = """You are a senior consumer insights strategist working with a performance marketing team at a DTC brand.

Below are {n} customer reviews for {brand}. Analyze them like a strategist preparing a creative brief.

Return ONLY valid JSON with this shape:
{{
  "summary": "2-3 sentence executive summary of what customers really care about",
  "pain_points": [{{"theme": str, "why_it_matters": str, "quote": str}}],
  "motivations": [{{"theme": str, "insight": str, "quote": str}}],
  "objections": [{{"theme": str, "how_to_handle": str, "quote": str}}],
  "segments": [{{"name": str, "description": str, "what_they_need_to_hear": str}}],
  "messaging_territories": [{{"territory": str, "angle": str, "hooks": [str, str, str]}}],
  "surprises": [str]
}}

Rules:
- Quotes must be copied verbatim from the reviews (short fragments are fine).
- "surprises" = themes a keyword search would likely miss.
- Hooks should be scroll-stopping first lines for a paid social ad, written in the customer's language.
- Max 5 items per list.

REVIEWS:
{reviews}
"""


def _sample_reviews(df: pd.DataFrame, max_reviews: int) -> pd.DataFrame:
    """Stratified sample so the model sees both happy and unhappy customers."""
    if len(df) <= max_reviews:
        return df
    per_label = max_reviews // df["sentiment_label"].nunique()
    parts = [g.sample(min(len(g), per_label), random_state=42) for _, g in df.groupby("sentiment_label")]
    return pd.concat(parts).head(max_reviews)


def llm_insights(df: pd.DataFrame, brand: str, max_reviews: int = 150, model: str = DEFAULT_MODEL) -> dict:
    try:
        import anthropic
    except ImportError as exc:
        raise RuntimeError("Install the LLM extra first: pip install -e '.[llm]'") from exc
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise RuntimeError("Set ANTHROPIC_API_KEY to use --llm (see .env.example).")

    sample = _sample_reviews(df, max_reviews)
    reviews_block = "\n".join(
        f"[{r.id}] {'' if pd.isna(r.rating) else f'({int(r.rating)}★) '}{r.text}" for r in sample.itertuples()
    )
    client = anthropic.Anthropic()
    response = client.messages.create(
        model=model,
        max_tokens=4000,
        messages=[{"role": "user", "content": PROMPT.format(n=len(sample), brand=brand, reviews=reviews_block)}],
    )
    raw = "".join(block.text for block in response.content if getattr(block, "type", "") == "text")
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        raise RuntimeError("The model didn't return JSON. Try again or lower --max-llm-reviews.")
    result = json.loads(match.group(0))
    result["_meta"] = {"model": model, "reviews_sent": len(sample)}
    return result
