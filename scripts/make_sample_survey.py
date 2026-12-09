"""Generate data/sample_survey.csv: a synthetic post-purchase survey for the
fictional brand Larkspur Sleep Co. Not real customer data.

The answers are weighted and correlated on purpose (for example TikTok buyers
worry more about price and "too good to be true", chiropractor referrals worry
about whether it works) so the analysis has real patterns to find. It also
includes the messy bits real exports have: junk answers, one-off write-ins with
personal details, blank rows from abandoned surveys, and private columns
(email, order number) the tool should never read.

    python scripts/make_sample_survey.py
"""

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

random.seed(7)
N = 320

CHANNELS = {
    "TikTok": 22, "Instagram": 14, "Google search": 16, "Chiropractor or physical therapist": 12,
    "Friend or family member": 13, "Podcast ad": 8, "Facebook": 7, "Review site or blog": 5, "Other": 3,
}
INFLUENCE = {
    "Customer reviews": 24, "Video showing the pillow": 14, "100-night trial": 18, "Recommendation from a professional": 12,
    "Recommendation from friend or family": 12, "Influencer or creator content": 10, "Price or discount": 7, "Brand website": 3,
}
TRIGGER = {
    "Neck or back pain got worse": 26, "Ongoing poor sleep": 22, "Buying a gift": 14, "Sale or discount": 14,
    "Old pillow wore out": 12, "Moving or new mattress": 7, "Saw it one too many times": 5,
}
CONCERN = {
    "Price": 30, "Whether it would actually work": 26, "Firmness for my sleep position": 16, "Too good to be true": 10,
    "Return process": 8, "No concerns": 10,
}
TIMING = {"Less than a week ago": 18, "1-4 weeks ago": 30, "1-3 months ago": 28, "3-6 months ago": 14, "More than 6 months ago": 10}
PAYMENT = {"Credit or debit card": 58, "Shop Pay": 18, "PayPal": 12, "Afterpay or Klarna": 9, "Gift card": 3}
POSITION = {"Side sleeper": 48, "Back sleeper": 30, "Stomach sleeper": 10, "Combination": 12}

# Channel-specific nudges: (question, answer) -> extra weight.
NUDGES = {
    "TikTok": {"concern": {"Price": 14, "Too good to be true": 16}, "influence": {"Influencer or creator content": 22, "Video showing the pillow": 10}, "timing": {"Less than a week ago": 14}},
    "Instagram": {"concern": {"Too good to be true": 8}, "influence": {"Influencer or creator content": 14}},
    "Chiropractor or physical therapist": {"concern": {"Whether it would actually work": 20}, "influence": {"Recommendation from a professional": 40}, "trigger": {"Neck or back pain got worse": 30}},
    "Google search": {"concern": {"Whether it would actually work": 10, "Firmness for my sleep position": 10}, "influence": {"Customer reviews": 18}, "timing": {"1-3 months ago": 10}},
    "Friend or family member": {"concern": {"No concerns": 14}, "influence": {"Recommendation from friend or family": 34}},
    "Podcast ad": {"influence": {"100-night trial": 18}, "timing": {"3-6 months ago": 10}},
}
WRITE_INS = [
    "my husband Dave kept stealing mine",
    "Saw it at my sister Karen's house in Ohio",
    "test", "n/a", "idk", ".",
    "my physio Mark Reynolds at Bayside Clinic told me to",
]


def pick(base: dict, extra: dict | None = None) -> str:
    weights = dict(base)
    for k, v in (extra or {}).items():
        weights[k] = weights.get(k, 0) + v
    return random.choices(list(weights), weights=list(weights.values()))[0]


def main() -> None:
    out = Path(__file__).resolve().parent.parent / "data" / "sample_survey.csv"
    start = datetime(2026, 9, 1)
    header = [
        "Submitted At", "Order Number", "Email",
        "How did you first hear about Larkspur?",
        "What most influenced your decision to buy?",
        "What made you decide to buy when you did?",
        "What was your biggest concern before buying?",
        "When did you first hear about Larkspur?",
        "How did you pay?",
        "What's your sleep position?",
        "Anything else you'd like to share?",
    ]
    rows = []
    for i in range(N):
        ch = pick(CHANNELS)
        nudge = NUDGES.get(ch, {})
        concern = pick(CONCERN, nudge.get("concern"))
        position = pick(POSITION)
        if concern == "Firmness for my sleep position" and random.random() < .5:
            position = "Side sleeper"
        row = [
            (start + timedelta(minutes=random.randint(0, 60 * 24 * 95))).strftime("%m/%d/%Y %H:%M:%S"),
            f"#LS{10400 + i}",
            f"customer{i}@example.com",
            ch,
            pick(INFLUENCE, nudge.get("influence")),
            pick(TRIGGER, nudge.get("trigger")),
            concern,
            pick(TIMING, nudge.get("timing")),
            pick(PAYMENT),
            position,
            random.choice(["", "", "", "Love it!", "Wish it came in a king size", "Took a week to adjust but worth it"]),
        ]
        # Real-world mess: write-ins, junk and abandoned surveys.
        if random.random() < .03:
            row[3] = random.choice(WRITE_INS)
        if random.random() < .02:
            row[6] = random.choice(["Whether my partner would like it", "test", ""])
        if random.random() < .04:
            row[3:10] = [""] * 7
        rows.append(row)

    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"Wrote {len(rows)} rows to {out}")


if __name__ == "__main__":
    main()
