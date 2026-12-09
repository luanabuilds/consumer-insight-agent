"""Command-line interface.

    cia analyze data/sample_reviews.csv --brand "Larkspur Sleep Co." --out reports/
"""

from __future__ import annotations

import argparse
import sys

from .pipeline import run_analysis
from .report import write_outputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cia", description="Consumer Insight Agent")
    sub = parser.add_subparsers(dest="command", required=True)

    a = sub.add_parser("analyze", help="Analyze a file of customer reviews")
    a.add_argument("path", help="CSV, JSON or JSONL file of reviews")
    a.add_argument("--brand", default="the brand", help="Brand name used in the report")
    a.add_argument("--out", default="reports", help="Output folder")
    a.add_argument("--segments", type=int, default=None, help="Number of audience segments (default: auto)")
    a.add_argument("--taxonomy", default=None, help="Custom taxonomy JSON (see examples/taxonomy_skincare.json)")
    a.add_argument("--llm", action="store_true", help="Add a Claude-powered strategist read (needs ANTHROPIC_API_KEY)")
    a.add_argument("--max-llm-reviews", type=int, default=150)

    sv = sub.add_parser("survey", help="Analyze a post-purchase survey export (multiple-choice answers)")
    sv.add_argument("path", help="CSV or JSON survey export")
    sv.add_argument("--col", action="append", default=[], metavar="ROLE=COLUMN",
                    help="Assign a column to a role: channel, influence, trigger, objection, timing, payment. Repeat per role.")
    sv.add_argument("--brand", default="the brand")
    sv.add_argument("--out", default="reports")
    sv.add_argument("--anonymize", default=None, help="JSON map that rewrites the brand and answer labels")
    sv.add_argument("--min-count", type=int, default=5, help="Hide answers given by fewer than N people (default 5)")
    sv.add_argument("--require", default=None, help="Only keep rows where this column is filled in")

    args = parser.parse_args(argv)
    if args.command == "survey":
        return _survey(args)
    try:
        report = run_analysis(
            args.path, brand=args.brand, n_segments=args.segments,
            taxonomy_path=args.taxonomy, use_llm=args.llm, max_llm_reviews=args.max_llm_reviews,
        )
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    paths = write_outputs(report, args.out)
    print(f"Analyzed {report.n} reviews for {report.brand.rstrip('.')}.")
    if report.motivations:
        print(f"  Top motivation: {report.motivations[0].name}")
    if report.pain_points:
        print(f"  Top pain point: {report.pain_points[0].name}")
    if report.territories:
        print(f"  Lead territory: {report.territories[0].name}")
    for kind, p in paths.items():
        print(f"  {kind:>8}: {p}")
    return 0


def _survey(args) -> int:
    import json
    from pathlib import Path

    from .survey import ROLES, run_survey, survey_to_markdown

    columns = {}
    for item in args.col:
        role, _, col = item.partition("=")
        if role not in ROLES or not col:
            print(f"Error: bad --col '{item}'. Use ROLE=COLUMN with ROLE in {ROLES}", file=sys.stderr)
            return 1
        columns[role] = col
    if not columns:
        print("Error: assign at least one column with --col ROLE=COLUMN", file=sys.stderr)
        return 1
    try:
        report = run_survey(args.path, columns, brand=args.brand, anonymize=args.anonymize,
                            min_count=args.min_count, filter_col=args.require)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    slug = "".join(c if c.isalnum() else "-" for c in report.brand.lower()).strip("-")
    slug = "-".join(filter(None, slug.split("-"))) or "survey"
    md = out / f"{slug}-survey-insights.md"
    md.write_text(survey_to_markdown(report), encoding="utf-8")
    js = out / f"{slug}-survey-insights.json"
    js.write_text(json.dumps({
        "brand": report.brand, "n": report.n,
        "distributions": {k: [dict(answer=a, count=c, share=s) for a, c, s in d.rows] for k, d in report.dists.items()},
        "messaging_territories": report.plays,
    }, indent=2), encoding="utf-8")
    print(f"Analyzed {report.n:,} survey responses for {report.brand}.")
    for kind, p in (("markdown", md), ("json", js)):
        print(f"  {kind:>8}: {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
