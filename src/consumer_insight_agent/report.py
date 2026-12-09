"""Render an InsightReport as a Markdown brief, a JSON file and a tagged CSV."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import date
from pathlib import Path

from .pipeline import InsightReport


def _pct(x: float) -> str:
    return f"{x * 100:.0f}%"


def _theme_table(themes, n: int, quote_negative: bool = False) -> list[str]:
    if not themes:
        return ["_Nothing detected._", ""]
    lines = ["| Theme | Reviews | Share | Avg. sentiment | Customer language |", "|---|---|---|---|---|"]
    for t in themes:
        quote = (t.top_quotes(1, most_negative=quote_negative) or [""])[0].replace("|", "/")
        lines.append(f"| **{t.name}** | {t.mentions} | {_pct(t.mentions / n)} | {t.avg_sentiment():+.2f} | \"{quote}\" |")
    return lines + [""]


def to_markdown(r: InsightReport) -> str:
    df = r.reviews
    dist = df["sentiment_label"].value_counts(normalize=True)
    avg_rating = df["rating"].dropna().mean()
    out = [
        f"# Consumer Insight Report: {r.brand}",
        "",
        f"_Generated {date.today().isoformat()} from {r.n} reviews by consumer-insight-agent._",
        "",
        "## At a glance",
        "",
        f"- **Reviews analyzed:** {r.n}" + (f" (avg. rating {avg_rating:.2f}★)" if avg_rating == avg_rating else ""),
        f"- **Sentiment:** {_pct(dist.get('positive', 0))} positive · {_pct(dist.get('mixed/neutral', 0))} mixed · {_pct(dist.get('negative', 0))} negative",
    ]
    if r.motivations:
        out.append(f"- **#1 reason to buy:** {r.motivations[0].name} ({r.motivations[0].mentions} reviews)")
    if r.pain_points:
        out.append(f"- **#1 pain point:** {r.pain_points[0].name} ({r.pain_points[0].mentions} reviews)")
    if r.objections:
        out.append(f"- **#1 objection to pre-empt:** {r.objections[0].name} ({r.objections[0].mentions} reviews)")
    if r.territories:
        out.append(f"- **Lead territory to test first:** {r.territories[0].name}")
    out.append("")

    out += ["## 1. Purchase motivations", "_Why people buy. These are your lead angles._", ""]
    out += _theme_table(r.motivations, r.n)
    out += ["## 2. Objections", "_What almost stopped them. Ads and landing pages should answer these before they're asked._", ""]
    out += _theme_table(r.objections, r.n)
    out += ["## 3. Pain points", "_What goes wrong after purchase. Counted only in negative contexts._", ""]
    out += _theme_table(r.pain_points, r.n, quote_negative=True)

    out += ["## 4. Audience segments", "_Clusters of reviewers who talk about the product the same way._", ""]
    if r.segments:
        for s in r.segments:
            rating = f", avg. {s.avg_rating}★" if s.avg_rating else ""
            out += [
                f"### {s.name}",
                f"- **Size:** {s.size} reviews ({_pct(s.share)}){rating}, sentiment {s.avg_sentiment:+.2f}",
                f"- **They talk about:** {', '.join(s.top_terms)}",
                f"- **In their words:** \"{s.example}\"",
                "",
            ]
    else:
        out += ["_Not enough reviews to segment (need 6+)._", ""]

    out += ["## 5. Recommended messaging territories", "_Ranked by reach × emotional intensity._", ""]
    for i, t in enumerate(r.territories, 1):
        out += [
            f"### {i}. {t.name}  ·  _{t.role}_",
            f"- **Built from:** {t.source_theme}",
            f"- **Core message:** {t.core_message}",
            f"- **Proof that makes it believable:** {t.proof}",
            f"- **Formats to test:** {t.formats}",
        ]
        if t.customer_language:
            out.append("- **Steal this language:** " + " / ".join(f"\"{q}\"" for q in t.customer_language))
        out.append("")

    if r.ops_flags:
        out += ["## 6. Fix before you scale", "_Operational issues ads can't solve. More spend sends more people into them._", ""]
        for f in r.ops_flags:
            out.append(f"- **{f.theme}**: {f.mentions} review{'s' if f.mentions != 1 else ''} ({_pct(f.share)}). e.g. \"{f.quote}\"")
        out.append("")

    if r.llm:
        out += _llm_section(r.llm)

    out += [
        "---",
        "_Method: VADER text sentiment blended with star ratings; taxonomy-based theme tagging at sentence level; "
        "TF-IDF + k-means segmentation. Keyword methods find what they're told to look for: treat this as a "
        "starting hypothesis to validate with creative tests, not a final answer._",
    ]
    return "\n".join(out)


def _llm_section(llm: dict) -> list[str]:
    out = ["## 7. Strategist read (LLM)", f"_Model: {llm.get('_meta', {}).get('model')}, {llm.get('_meta', {}).get('reviews_sent')} reviews._", ""]
    if llm.get("summary"):
        out += [f"> {llm['summary']}", ""]
    for seg in llm.get("segments", []):
        out.append(f"- **{seg.get('name')}**: {seg.get('description')} _Needs to hear:_ {seg.get('what_they_need_to_hear')}")
    out.append("")
    for terr in llm.get("messaging_territories", []):
        out.append(f"**{terr.get('territory')}**: {terr.get('angle')}")
        out += [f"  - \"{h}\"" for h in terr.get("hooks", [])]
    if llm.get("surprises"):
        out += ["", "**What keyword analysis missed:**"] + [f"- {s}" for s in llm["surprises"]]
    return out + [""]


def to_json(r: InsightReport) -> dict:
    def theme(t):
        return {"name": t.name, "mentions": t.mentions, "share": round(t.mentions / r.n, 3),
                "avg_sentiment": t.avg_sentiment(), "quotes": t.top_quotes(3)}
    return {
        "brand": r.brand,
        "n_reviews": r.n,
        "sentiment_distribution": r.reviews["sentiment_label"].value_counts().to_dict(),
        "motivations": [theme(t) for t in r.motivations],
        "objections": [theme(t) for t in r.objections],
        "pain_points": [theme(t) for t in r.pain_points],
        "segments": [asdict(s) for s in r.segments],
        "messaging_territories": [asdict(t) for t in r.territories],
        "ops_flags": [asdict(f) for f in r.ops_flags],
        "llm": r.llm,
    }


def write_outputs(r: InsightReport, out_dir: str | Path) -> dict[str, Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = "".join(c if c.isalnum() else "-" for c in r.brand.lower()).strip("-") or "report"
    paths = {
        "markdown": out_dir / f"{slug}-insights.md",
        "json": out_dir / f"{slug}-insights.json",
        "csv": out_dir / f"{slug}-reviews-tagged.csv",
    }
    paths["markdown"].write_text(to_markdown(r), encoding="utf-8")
    paths["json"].write_text(json.dumps(to_json(r), indent=2, default=str), encoding="utf-8")

    # Tagged review-level file: handy for pivoting in Sheets.
    tagged = r.reviews.copy()
    for lens, themes in (("motivations", r.motivations), ("objections", r.objections), ("pain_points", r.pain_points)):
        lookup: dict[int, list[str]] = {}
        for t in themes:
            for rid in t.review_ids:
                lookup.setdefault(rid, []).append(t.name)
        tagged[lens] = tagged["id"].map(lambda i: "; ".join(lookup.get(i, [])))
    tagged.to_csv(paths["csv"], index=False)
    return paths
