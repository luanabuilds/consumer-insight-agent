"""Turn themes into recommended messaging territories.

Logic a media buyer would recognize:
  * Motivations become "lead" territories: the reasons to buy you put up front.
  * Objections become "handle" territories: the doubts your ads should pre-empt.
  * Pain points are split: some are fixable with messaging (expectations,
    fit, adjustment), others are operational (shipping, quality, service) and
    should be fixed before you spend more money driving traffic into them.
"""

from __future__ import annotations

from dataclasses import dataclass

from .extract import Theme
from .taxonomy import TERRITORY_PLAYBOOK

OPERATIONAL_PAIN_POINTS = {"Shipping & delivery", "Quality & durability", "Customer service", "Returns & refunds", "Smell / materials"}
PAIN_TO_TERRITORY = {
    "Price / value": "Price hesitation",
    "Size & fit": "Fit uncertainty",
    "Expectations vs. ads": "Adjustment period",
    "Setup & ease of use": "Adjustment period",
}


@dataclass
class Territory:
    name: str
    role: str            # "Lead with" | "Handle the objection" | "Pre-empt the complaint"
    source_theme: str
    score: float
    core_message: str
    proof: str
    formats: str
    customer_language: list[str]


@dataclass
class OpsFlag:
    theme: str
    mentions: int
    share: float
    quote: str


def recommend_territories(
    motivations: list[Theme],
    objections: list[Theme],
    pain_points: list[Theme],
    n_reviews: int,
    top_n: int = 6,
) -> tuple[list[Territory], list[OpsFlag]]:
    territories: dict[str, Territory] = {}

    def add(theme: Theme, playbook_key: str, role: str, weight: float):
        if playbook_key not in TERRITORY_PLAYBOOK:
            return
        name, message, proof, formats = TERRITORY_PLAYBOOK[playbook_key]
        # Reach (how many talk about it) x intensity (how strongly they feel).
        score = round(weight * theme.mentions / max(n_reviews, 1) * (1 + abs(theme.avg_sentiment())), 3)
        existing = territories.get(name)
        if existing and existing.score >= score:
            return
        territories[name] = Territory(
            name=name, role=role, source_theme=theme.name, score=score,
            core_message=message, proof=proof, formats=formats,
            customer_language=theme.top_quotes(2),
        )

    for t in motivations:
        add(t, t.name, "Lead with", weight=1.0)
    for t in objections:
        add(t, t.name, "Handle the objection", weight=0.9)
    for t in pain_points:
        if t.name in PAIN_TO_TERRITORY:
            add(t, PAIN_TO_TERRITORY[t.name], "Pre-empt the complaint", weight=0.8)

    ops_flags = [
        OpsFlag(theme=t.name, mentions=t.mentions, share=round(t.mentions / max(n_reviews, 1), 3),
                quote=(t.top_quotes(1, most_negative=True) or [""])[0])
        for t in pain_points if t.name in OPERATIONAL_PAIN_POINTS
    ]

    ranked = sorted(territories.values(), key=lambda x: x.score, reverse=True)[:top_n]
    return ranked, ops_flags
