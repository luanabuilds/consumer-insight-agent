from pathlib import Path

import pandas as pd
import pytest

from consumer_insight_agent import run_analysis
from consumer_insight_agent.cli import main
from consumer_insight_agent.loader import load_reviews, scrub_pii
from consumer_insight_agent.sentiment import label, rating_to_score

SAMPLE = Path(__file__).parent.parent / "data" / "sample_reviews.csv"


def test_scrub_pii_removes_contact_details():
    text = "Email me at jane.doe@example.com or call +1 (555) 123-4567, see https://x.co/abc"
    cleaned = scrub_pii(text)
    assert "example.com" not in cleaned
    assert "555" not in cleaned
    assert "https" not in cleaned


def test_loader_maps_aliases_and_dedupes(tmp_path):
    path = tmp_path / "reviews.csv"
    pd.DataFrame({
        "Stars": [5, 5, 1],
        "Review_Body": ["This is a lovely product, really.", "This is a lovely product, really.", "Arrived broken and late."],
    }).to_csv(path, index=False)
    df = load_reviews(path)
    assert list(df.columns) == ["id", "text", "rating", "date", "source"]
    assert len(df) == 2  # duplicate removed


def test_loader_requires_text_column(tmp_path):
    path = tmp_path / "bad.csv"
    pd.DataFrame({"stars": [5]}).to_csv(path, index=False)
    with pytest.raises(ValueError):
        load_reviews(path)


def test_sentiment_helpers():
    assert rating_to_score(5) == 1.0
    assert rating_to_score(1) == -1.0
    assert label(0.6) == "positive"
    assert label(-0.6) == "negative"
    assert label(0.0) == "mixed/neutral"


def test_full_pipeline_on_sample():
    report = run_analysis(SAMPLE, brand="Test Brand")
    assert report.n > 30
    motivation_names = [t.name for t in report.motivations]
    assert "Pain relief / health" in motivation_names
    assert any(t.name == "Shipping & delivery" for t in report.pain_points)
    assert any(t.name == "Price hesitation" for t in report.objections)
    assert 2 <= len(report.segments) <= 6
    assert report.territories, "should recommend at least one messaging territory"
    # Every quote must be real customer language from the dataset.
    corpus = " ".join(report.reviews["text"])
    for t in report.territories:
        for q in t.customer_language:
            assert q in corpus


def test_positive_mentions_are_not_pain_points(tmp_path):
    path = tmp_path / "reviews.csv"
    pd.DataFrame({
        "rating": [5, 5, 5, 1],
        "review": [
            "Shipping was fast and the quality is amazing, I love it so much!",
            "Wonderful, fast shipping and great customer service. Highly recommend.",
            "Best purchase ever, delivery was quick and painless. So happy.",
            "Shipping took forever and it arrived broken. Terrible.",
        ],
    }).to_csv(path, index=False)
    report = run_analysis(path)
    shipping = next(t for t in report.pain_points if t.name == "Shipping & delivery")
    assert shipping.mentions == 1


def test_cli_writes_outputs(tmp_path):
    exit_code = main(["analyze", str(SAMPLE), "--brand", "CLI Test", "--out", str(tmp_path)])
    assert exit_code == 0
    assert (tmp_path / "cli-test-insights.md").exists()
    assert (tmp_path / "cli-test-insights.json").exists()
    assert (tmp_path / "cli-test-reviews-tagged.csv").exists()


def test_survey_mode_pools_writeins_and_anonymizes(tmp_path):
    import json

    from consumer_insight_agent.survey import run_survey, survey_to_markdown

    rows = (
        [{"heard": "Google Search", "concern": "Cost", "secret": "order 123"}] * 12
        + [{"heard": "AcmeCo Facebook group", "concern": "Effectiveness", "secret": "x"}] * 8
        + [{"heard": "My neighbor Jane Smith told me", "concern": "Test", "secret": "y"}]
    )
    path = tmp_path / "survey.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    anon = tmp_path / "anon.json"
    anon.write_text(json.dumps({"brand": "Client A", "patterns": {"acmeco": "the brand's"}}))

    report = run_survey(path, {"channel": "heard", "objection": "concern"}, anonymize=anon, min_count=5)
    md = survey_to_markdown(report)
    assert report.brand == "Client A"
    assert "Jane Smith" not in md          # one-off write-in pooled, never printed
    assert "AcmeCo" not in md              # anonymized
    assert "order 123" not in md           # unassigned columns never read
    assert any(p["territory"] == "Worth every penny" for p in report.plays)
