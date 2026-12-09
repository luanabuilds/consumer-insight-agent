"""Audience segmentation.

Clusters reviews by what people talk about (TF-IDF + k-means), then describes
each cluster by its top terms, dominant motivation and sentiment. A cluster is
a rough proxy for a persona: a group of buyers who share a reason for buying
and a vocabulary, which is exactly what you need to brief creative.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer

from .extract import Theme

# Words that appear everywhere in product reviews and say nothing about the segment.
REVIEW_STOP_WORDS = {
    "product", "love", "great", "good", "really", "just", "like", "bought", "buy",
    "would", "one", "get", "got", "also", "much", "well", "even", "use", "used",
    "pillow", "pillows",  # category noun for the sample data; harmless elsewhere
}


@dataclass
class Segment:
    id: int
    size: int
    share: float
    top_terms: list[str]
    dominant_motivation: str | None
    avg_sentiment: float
    avg_rating: float | None
    example: str
    name: str = ""


def choose_k(n_reviews: int, requested: int | None) -> int:
    if requested:
        return max(2, min(requested, n_reviews // 3))
    # Small datasets: 3 segments. Larger: grow slowly, cap at 6 (more isn't actionable).
    return int(np.clip(round(np.sqrt(n_reviews / 8)), 3, 6)) if n_reviews >= 12 else 2


def build_segments(df: pd.DataFrame, motivations: list[Theme], k: int | None = None, seed: int = 42) -> list[Segment]:
    if len(df) < 6:
        return []

    stop_words = list(ENGLISH_STOP_WORDS | REVIEW_STOP_WORDS)
    vectorizer = TfidfVectorizer(stop_words=stop_words, ngram_range=(1, 2), min_df=2, max_df=0.6)
    X = vectorizer.fit_transform(df["text"])
    k = choose_k(len(df), k)
    model = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(X)
    terms = np.array(vectorizer.get_feature_names_out())

    review_to_motivations: dict[int, list[str]] = {}
    for theme in motivations:
        for rid in theme.review_ids:
            review_to_motivations.setdefault(rid, []).append(theme.name)

    segments = []
    for cluster_id in range(k):
        mask = model.labels_ == cluster_id
        members = df[mask]
        if members.empty:
            continue
        centroid = model.cluster_centers_[cluster_id]
        top_terms = terms[np.argsort(centroid)[::-1][:6]].tolist()

        counts: dict[str, int] = {}
        for rid in members["id"]:
            for m in review_to_motivations.get(rid, []):
                counts[m] = counts.get(m, 0) + 1
        dominant = max(counts, key=counts.get) if counts else None

        # Most "central" review as the example voice of the segment.
        sims = X[mask] @ centroid
        example = members.iloc[int(np.argmax(sims))]["text"]

        ratings = members["rating"].dropna()
        segments.append(Segment(
            id=cluster_id + 1,
            size=int(mask.sum()),
            share=round(mask.mean(), 3),
            top_terms=top_terms,
            dominant_motivation=dominant,
            avg_sentiment=round(members["sentiment"].mean(), 3),
            avg_rating=round(ratings.mean(), 2) if len(ratings) else None,
            example=example,
        ))

    for seg in segments:
        seg.name = _name_segment(seg)
    return sorted(segments, key=lambda s: s.size, reverse=True)


def _name_segment(seg: Segment) -> str:
    mood = "Advocates" if seg.avg_sentiment >= 0.35 else "Detractors" if seg.avg_sentiment <= -0.1 else "Fence-sitters"
    driver = seg.dominant_motivation or seg.top_terms[0].title()
    return f"{driver}: {mood}"
