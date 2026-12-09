"""Load and clean review data from CSV or JSON.

The loader is deliberately forgiving about column names so you can drop in
exports from Shopify review apps, Trustpilot, Amazon (where permitted), survey
tools, etc. without reformatting them by hand.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

# Common column names mapped to the canonical schema.
COLUMN_ALIASES = {
    "text": ["text", "review", "review_text", "body", "content", "comment", "review_body", "response"],
    "title": ["title", "review_title", "headline", "summary"],
    "rating": ["rating", "stars", "score", "star_rating", "review_score"],
    "date": ["date", "created_at", "review_date", "submitted_at", "timestamp"],
    "source": ["source", "platform", "channel", "site"],
}

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(?:\+?\d[\d\s().-]{7,}\d)")
URL_RE = re.compile(r"https?://\S+")


def _find_column(columns: list[str], aliases: list[str]) -> str | None:
    lowered = {c.lower().strip(): c for c in columns}
    for alias in aliases:
        if alias in lowered:
            return lowered[alias]
    return None


def scrub_pii(text: str) -> str:
    """Remove emails, phone numbers and URLs so they never reach a report or an API."""
    text = EMAIL_RE.sub("[email]", text)
    text = URL_RE.sub("[link]", text)
    text = PHONE_RE.sub("[phone]", text)
    return text


def load_reviews(path: str | Path) -> pd.DataFrame:
    """Load reviews into a DataFrame with columns: id, text, rating, date, source."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"No file at {path}")

    if path.suffix.lower() == ".csv":
        raw = pd.read_csv(path)
    elif path.suffix.lower() in {".json", ".jsonl"}:
        raw = pd.read_json(path, lines=path.suffix.lower() == ".jsonl")
    else:
        raise ValueError("Supported formats: .csv, .json, .jsonl")

    cols = list(raw.columns)
    mapped = {key: _find_column(cols, aliases) for key, aliases in COLUMN_ALIASES.items()}
    if mapped["text"] is None:
        raise ValueError(f"Couldn't find a review text column. Columns found: {cols}")

    df = pd.DataFrame()
    text = raw[mapped["text"]].fillna("").astype(str)
    if mapped["title"]:
        title = raw[mapped["title"]].fillna("").astype(str)
        text = (title.str.strip() + ". " + text).str.lstrip(". ")
    df["text"] = text.map(lambda t: scrub_pii(" ".join(t.split())))
    df["rating"] = pd.to_numeric(raw[mapped["rating"]], errors="coerce") if mapped["rating"] else pd.NA
    df["date"] = pd.to_datetime(raw[mapped["date"]], errors="coerce") if mapped["date"] else pd.NaT
    df["source"] = raw[mapped["source"]].astype(str) if mapped["source"] else "unknown"

    # Drop empties and exact duplicates (review syndication creates lots of these).
    df = df[df["text"].str.len() >= 15]
    df = df.drop_duplicates(subset="text").reset_index(drop=True)
    df.insert(0, "id", range(1, len(df) + 1))
    return df
