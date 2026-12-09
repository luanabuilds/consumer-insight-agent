"""Rule-based theme extraction.

Splits each review into sentences, tags sentences against the taxonomy, and
keeps the matching sentences as evidence. Every insight in the final report is
traceable back to real customer language, which is the whole point: the best
ad copy is usually already sitting in your reviews.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

from .sentiment import text_sentiment

SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


@dataclass
class Theme:
    lens: str                    # "pain_point" | "motivation" | "objection"
    name: str
    review_ids: set[int] = field(default_factory=set)
    evidence: list[tuple[int, str, float]] = field(default_factory=list)  # (review_id, sentence, sentiment)

    @property
    def mentions(self) -> int:
        return len(self.review_ids)

    def avg_sentiment(self) -> float:
        if not self.evidence:
            return 0.0
        return round(sum(s for _, _, s in self.evidence) / len(self.evidence), 3)

    def top_quotes(self, n: int = 3, most_negative: bool = False) -> list[str]:
        """Pick representative quotes: emotionally charged, specific (not just a title), one per review."""
        seen, quotes = set(), []

        def rank(e):
            specificity = min(len(e[1]), 120) / 120  # favor full sentences over 3-word titles
            emotion = -e[2] if most_negative else abs(e[2])
            return -(emotion + 0.5 * specificity)

        for rid, sentence, _ in sorted(self.evidence, key=rank):
            if rid in seen or len(sentence) < 25:
                continue
            seen.add(rid)
            quotes.append(sentence)
            if len(quotes) == n:
                break
        return quotes


def _compile(lexicon: dict[str, list[str]]) -> dict[str, re.Pattern]:
    return {
        name: re.compile(r"\b(?:" + "|".join(re.escape(t) for t in terms) + r")", re.IGNORECASE)
        for name, terms in lexicon.items()
    }


def extract_themes(df: pd.DataFrame, lexicon: dict[str, list[str]], lens: str) -> list[Theme]:
    patterns = _compile(lexicon)
    themes = {name: Theme(lens=lens, name=name) for name in lexicon}

    for row in df.itertuples():
        for sentence in SENTENCE_SPLIT.split(row.text):
            sentence = sentence.strip()
            if not sentence:
                continue
            for name, pattern in patterns.items():
                if pattern.search(sentence):
                    theme = themes[name]
                    theme.review_ids.add(row.id)
                    theme.evidence.append((row.id, sentence, text_sentiment(sentence)))

    # Pain points only count when the sentence or the review is negative;
    # "no shipping issues!" isn't a pain point.
    if lens == "pain_point":
        sentiment_by_id = dict(zip(df["id"], df["sentiment"]))
        for theme in themes.values():
            theme.evidence = [e for e in theme.evidence if e[2] <= -0.4 or sentiment_by_id.get(e[0], 0) < 0.25]
            theme.review_ids = {e[0] for e in theme.evidence}

    return sorted((t for t in themes.values() if t.mentions), key=lambda t: t.mentions, reverse=True)
