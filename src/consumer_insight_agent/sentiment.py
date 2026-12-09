"""Sentiment scoring.

VADER handles text sentiment well for short, informal reviews. When a star
rating exists we blend the two, because star ratings are the customer's own
verdict and text alone misses sarcasm and mixed reviews.
"""

from __future__ import annotations

import pandas as pd
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

_analyzer = SentimentIntensityAnalyzer()


def text_sentiment(text: str) -> float:
    """Compound score from -1 (very negative) to +1 (very positive)."""
    return _analyzer.polarity_scores(text)["compound"]


def rating_to_score(rating: float) -> float:
    """Map a 1-5 star rating onto -1..+1."""
    return (float(rating) - 3.0) / 2.0


def label(score: float) -> str:
    if score >= 0.25:
        return "positive"
    if score <= -0.25:
        return "negative"
    return "mixed/neutral"


def score_reviews(df: pd.DataFrame, text_weight: float = 0.5) -> pd.DataFrame:
    """Add text_sentiment, sentiment (blended) and sentiment_label columns."""
    df = df.copy()
    df["text_sentiment"] = df["text"].map(text_sentiment)

    def blend(row) -> float:
        if pd.notna(row["rating"]):
            return text_weight * row["text_sentiment"] + (1 - text_weight) * rating_to_score(row["rating"])
        return row["text_sentiment"]

    df["sentiment"] = df.apply(blend, axis=1).round(3)
    df["sentiment_label"] = df["sentiment"].map(label)
    return df
