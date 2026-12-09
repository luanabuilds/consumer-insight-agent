"""Survey mode: analyze structured post-purchase surveys (zero-party data).

Post-purchase surveys ("How did you hear about us?", "What almost stopped
you?") are the most honest acquisition data a DTC brand owns. Reviews tell you
what people think *after* using the product; surveys tell you what got them to
buy. This module turns multiple-choice survey exports (Fairing, KnoCommerce,
Typeform, Google Forms...) into the same insight lenses as review mode.

You tell it which column plays which role:

    channel     How did you first hear about us?
    influence   What most influenced your decision?
    trigger     What made you buy now?
    objection   What was your biggest concern before buying?
    timing      When did you first hear about us? (consideration window)
    payment     How did you pay?

Privacy by design:
  * Only columns you assign a role are read. Everything else (names, order
    numbers, free-text notes) is never loaded into the report.
  * Answers given by fewer than `min_count` people are pooled into
    "Other (write-ins)" and never printed, because one-off write-ins are
    where personal details hide.
  * An optional anonymization map rewrites labels and the brand name so a
    report can be shared without identifying the client.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

ROLES = ["channel", "influence", "trigger", "objection", "timing", "payment"]
JUNK = {"", "n", "na", "n/a", "test", "none", "-", "."}

# Survey answers -> messaging playbook. Keyword match on the (anonymized) label.
OBJECTION_PLAYS = [
    (r"too good|skeptic|sceptic|trust|believ|scam|gimmick", "Don't take our word for it", "Let skeptics-turned-believers do the talking: 'I was skeptical but...' reviews and third-party ratings."),
    (r"return|refund|trial|guarantee|risk", "Try it risk-free", "Make the trial or guarantee the hero of the ad, not the fine print."),
    (r"firm|fit|size|position|which one", "Find your fit", "Help people pick the right option: a quiz, a fit guide, testimonials from people like them."),
    (r"cost|price|expens|afford", "Worth every penny", "Reframe price against the cost of the problem; surface funding, financing and payment options in the ad, not at checkout."),
    (r"effective|work|accura|false|reliab", "Proof it works", "Lead with evidence: demo footage, accuracy data, real-world results stories."),
    (r"compar|other|alternative|competitor", "Why us, not them", "Side-by-side comparison content; name the trade-offs honestly."),
    (r"setup|set up|ease|install|use", "Up and running in minutes", "Show setup end to end in under 60 seconds."),
    (r"privacy|data|security", "Your data stays yours", "Explain where data lives and who can see it, in plain language."),
    (r"insurance|coverage|fund", "We'll help you pay for it", "Make coverage and funding guidance a hero message."),
]
MOTIVATION_PLAYS = [
    (r"pain|ache|injur|stiff", "Relief you can feel", "Lead with the problem in the customer's own words; before/after testimonials."),
    (r"gift|present", "The gift they'll actually use", "Gift-led creative and bundles timed to gifting moments."),
    (r"sale|discount|price|deal", "Give them a reason to buy now", "Offer-led creative around a clear promo calendar; don't train buyers to wait for sales."),
    (r"wore out|worn|replace|old |new mattress|moving", "The upgrade moment", "Target life events (moving, new mattress) and 'time to replace' reminders."),
    (r"trial|guarantee|risk", "Try it risk-free", "Make the trial or guarantee the hero of the ad, not the fine print."),
    (r"influencer|creator|tiktok|instagram|one too many", "Creator-led proof", "Scale creator and UGC content; it is doing the persuading."),
    (r"poor sleep|sleep", "Wake up different", "Sell the outcome (mornings, energy, mood), not the features."),
    (r"peace of mind|worry|safe", "Peace of mind, every night", "Sell the emotional outcome: sleeping again, worrying less."),
    (r"diagnos|health event|recent|incident", "The moment that changes everything", "Meet people at the trigger moment with urgent, empathetic creative."),
    (r"doctor|specialist|clinic|hospital|provider", "Recommended by the experts", "Clinician-facing content and 'my doctor recommended it' testimonials."),
    (r"review|testimonial|parent|caregiver|family|friend|community|facebook discussion", "From people like you", "UGC and community testimonials outperform polished brand claims here."),
    (r"website|video|demo", "See it to believe it", "Demo-led video; your site is doing persuasive work, so send traffic to it."),
    (r"foundation|organization|charity|support group|webinar", "Trusted by the organizations you trust", "Partnerships and co-branded content with patient/community organizations."),
    (r"fund|grant|waiver|insurance|approval", "Funding unlocks the sale", "Retarget people waiting on funding; remind them when budgets reset."),
]


@dataclass
class Distribution:
    role: str
    question: str
    n: int
    rows: list[tuple[str, int, float]]   # (answer, count, share)
    pooled: int = 0                      # write-ins pooled into Other

    def top(self, k: int = 1) -> list[tuple[str, int, float]]:
        return [r for r in self.rows if not r[0].startswith("Other")][:k]


@dataclass
class SurveyReport:
    brand: str
    n: int
    dists: dict[str, Distribution]
    crosstab: pd.DataFrame | None
    plays: list[dict] = field(default_factory=list)


def load_anonymizer(path: str | Path | None) -> dict:
    if not path:
        return {"brand": None, "labels": {}, "patterns": {}}
    data = json.loads(Path(path).read_text())
    return {"brand": data.get("brand"), "labels": data.get("labels", {}), "patterns": data.get("patterns", {})}


def _clean(value, anon: dict) -> str | None:
    if pd.isna(value):
        return None
    text = " ".join(str(value).split())
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)  # strip markdown links
    if text.lower().strip(" .") in JUNK:
        return None
    if text in anon["labels"]:
        return anon["labels"][text]
    for pattern, repl in anon["patterns"].items():
        text = re.sub(pattern, repl, text, flags=re.IGNORECASE)
    return text[0].upper() + text[1:] if text else None


def _distribution(series: pd.Series, role: str, question: str, min_count: int) -> Distribution:
    s = series.dropna()
    # Multi-select answers ("A, B, C") are not split: single-choice roles only.
    counts = s.value_counts()
    keep = counts[counts >= min_count]
    pooled = int(counts[counts < min_count].sum())
    n = int(len(s))
    rows = [(str(a), int(c), round(c / n, 3)) for a, c in keep.items()]
    if pooled:
        rows.append(("Other (write-ins, not shown)", pooled, round(pooled / n, 3)))
    return Distribution(role=role, question=question, n=n, rows=rows, pooled=pooled)


def _plays(dists: dict[str, Distribution]) -> list[dict]:
    plays: dict[str, dict] = {}

    def add(answer: str, share: float, rules, role_label: str):
        for pattern, name, message in rules:
            if re.search(pattern, answer, re.IGNORECASE):
                if name not in plays or plays[name]["share"] < share:
                    plays[name] = {"territory": name, "role": role_label, "evidence": f"{answer} ({share * 100:.0f}%)",
                                   "message": message, "share": share}
                return

    if "objection" in dists:
        for a, _, sh in dists["objection"].top(4):
            add(a, sh, OBJECTION_PLAYS, "Handle the objection")
    for role in ("trigger", "influence"):
        if role in dists:
            for a, _, sh in dists[role].top(4):
                add(a, sh, MOTIVATION_PLAYS, "Lead with")
    if "payment" in dists:  # only the funding play applies to how people paid
        funding = [r for r in MOTIVATION_PLAYS if r[1] == "Funding unlocks the sale"]
        for a, _, sh in dists["payment"].top(4):
            add(a, sh, funding, "Lead with")
    return sorted(plays.values(), key=lambda p: p["share"], reverse=True)


def run_survey(path: str | Path, columns: dict[str, str], brand: str = "the brand",
               anonymize: str | Path | None = None, min_count: int = 5,
               filter_col: str | None = None) -> SurveyReport:
    raw = pd.read_csv(path) if str(path).lower().endswith(".csv") else pd.read_json(path)
    missing = [c for c in columns.values() if c not in raw.columns]
    if missing:
        raise ValueError(f"Columns not found: {missing}")
    if filter_col:
        raw = raw[raw[filter_col].notna()]

    anon = load_anonymizer(anonymize)
    brand = anon["brand"] or brand
    df = pd.DataFrame({role: raw[col].map(lambda v: _clean(v, anon)) for role, col in columns.items()})
    df = df.dropna(how="all")

    dists = {role: _distribution(df[role], role, columns[role] if not anon["brand"] else role.title(), min_count)
             for role in columns}

    crosstab = None
    if "channel" in df and "objection" in df:
        sub = df.dropna(subset=["channel", "objection"])
        top_ch = [a for a, _, _ in dists["channel"].top(6)]
        top_ob = [a for a, _, _ in dists["objection"].top(6) if not re.match(r"no(ne)?\b", a, re.I)][:4]
        sub = sub[sub["channel"].isin(top_ch) & sub["objection"].isin(top_ob)]
        if not sub.empty:
            crosstab = (pd.crosstab(sub["channel"], sub["objection"], normalize="index") * 100).round(0)
            crosstab = crosstab.reindex(index=top_ch, columns=top_ob).dropna(how="all")

    return SurveyReport(brand=brand, n=len(df), dists=dists, crosstab=crosstab, plays=_plays(dists))


ROLE_TITLES = {
    "channel": "Where buyers first heard about you",
    "influence": "What most influenced the purchase",
    "trigger": "What made them buy *now*",
    "objection": "Biggest concern before buying",
    "timing": "Consideration window (first heard → bought)",
    "payment": "How they paid",
}
ROLE_NOTES = {
    "channel": "_Self-reported attribution. Compare with platform-reported conversions: the gap is your dark-social and word-of-mouth share._",
    "influence": "_What did the persuading. This is where creative proof should come from._",
    "trigger": "_The moment of need. Build creative and audiences around these moments._",
    "objection": "_What your ads and landing page must answer before checkout._",
    "timing": "_How long people deliberate. Drives retargeting windows and attribution settings._",
    "payment": "_Who actually pays shapes the offer: financing, funding guidance, gifting._",
}


def survey_to_markdown(r: SurveyReport) -> str:
    from datetime import date
    out = [f"# Post-Purchase Survey Insights: {r.brand}", "",
           f"_Generated {date.today().isoformat()} from {r.n:,} survey responses by consumer-insight-agent (survey mode)._", "",
           "## At a glance", ""]
    for role in ROLES:
        if role in r.dists and r.dists[role].top():
            a, c, sh = r.dists[role].top()[0]
            out.append(f"- **{ROLE_TITLES[role].replace('*', '')}:** {a} ({sh * 100:.0f}%)")
    out.append("")

    for i, role in enumerate([x for x in ROLES if x in r.dists], 1):
        d = r.dists[role]
        out += [f"## {i}. {ROLE_TITLES[role]}", ROLE_NOTES[role], "", f"| Answer | Responses | Share |", "|---|---|---|"]
        for a, c, sh in d.rows[:10]:
            bar = "█" * max(1, round(sh * 40))
            out.append(f"| {a} | {c:,} | {sh * 100:.0f}% {bar} |")
        out.append("")

    if r.crosstab is not None and not r.crosstab.empty:
        out += ["## Concerns by acquisition channel", "_Row %: of buyers who first heard via this channel, what they worried about most. Use it to tailor creative per channel._", ""]
        cols = list(r.crosstab.columns)
        out += ["| First heard via | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"]
        for ch, row in r.crosstab.iterrows():
            cells = []
            for c in cols:
                v = row[c]
                peak = v == row.max()
                cells.append(f"**{v:.0f}%**" if peak else f"{v:.0f}%")
            out.append(f"| {ch} | " + " | ".join(cells) + " |")
        out.append("")

    if r.plays:
        out += ["## Recommended messaging territories", "_Ranked by share of buyers each one speaks to._", ""]
        for i, p in enumerate(r.plays, 1):
            out += [f"### {i}. {p['territory']}  ·  _{p['role']}_", f"- **Evidence:** {p['evidence']}", f"- **Play:** {p['message']}", ""]

    out += ["---", "_Method: single-choice survey answers, normalized and anonymized; answers from fewer than 5 respondents pooled "
            "and never shown. Self-reported data: directionally strong, not a substitute for incrementality testing._"]
    return "\n".join(out)
