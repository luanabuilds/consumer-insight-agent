"""End-to-end pipeline: load -> score -> extract -> segment -> recommend."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from .extract import Theme, extract_themes
from .loader import load_reviews
from .messaging import OpsFlag, Territory, recommend_territories
from .segments import Segment, build_segments
from .sentiment import score_reviews
from . import taxonomy as default_taxonomy


@dataclass
class InsightReport:
    brand: str
    reviews: pd.DataFrame
    pain_points: list[Theme]
    motivations: list[Theme]
    objections: list[Theme]
    segments: list[Segment]
    territories: list[Territory]
    ops_flags: list[OpsFlag]
    llm: dict | None = field(default=None)

    @property
    def n(self) -> int:
        return len(self.reviews)


def load_taxonomy(path: str | Path | None) -> tuple[dict, dict, dict]:
    if not path:
        return default_taxonomy.PAIN_POINTS, default_taxonomy.MOTIVATIONS, default_taxonomy.OBJECTIONS
    data = json.loads(Path(path).read_text())
    return (
        data.get("pain_points", default_taxonomy.PAIN_POINTS),
        data.get("motivations", default_taxonomy.MOTIVATIONS),
        data.get("objections", default_taxonomy.OBJECTIONS),
    )


def run_analysis(
    data: str | Path | pd.DataFrame,
    brand: str = "the brand",
    n_segments: int | None = None,
    taxonomy_path: str | Path | None = None,
    use_llm: bool = False,
    max_llm_reviews: int = 150,
) -> InsightReport:
    df = data if isinstance(data, pd.DataFrame) else load_reviews(data)
    if df.empty:
        raise ValueError("No usable reviews after cleaning.")
    df = score_reviews(df)

    pain_lex, motiv_lex, obj_lex = load_taxonomy(taxonomy_path)
    pain_points = extract_themes(df, pain_lex, "pain_point")
    motivations = extract_themes(df, motiv_lex, "motivation")
    objections = extract_themes(df, obj_lex, "objection")
    segments = build_segments(df, motivations, k=n_segments)
    territories, ops_flags = recommend_territories(motivations, objections, pain_points, len(df))

    llm_result = None
    if use_llm:
        from .llm import llm_insights
        llm_result = llm_insights(df, brand, max_reviews=max_llm_reviews)

    return InsightReport(
        brand=brand, reviews=df, pain_points=pain_points, motivations=motivations,
        objections=objections, segments=segments, territories=territories,
        ops_flags=ops_flags, llm=llm_result,
    )
