# consumer-insight-agent

**Turn customer reviews into a creative brief.**

A research tool that reads publicly available customer reviews (or research data you have permission to use) and turns them into the insights a performance marketing team actually needs: why people buy, what almost stopped them, what goes wrong, who the audiences are, and which messaging territories to test first.

```
cia analyze data/sample_reviews.csv --brand "Larkspur Sleep Co."
```

```
Analyzed 36 reviews for Larkspur Sleep Co.
  Top motivation: Pain relief / health
  Top pain point: Returns & refunds
  Lead territory: Relief you can feel
  markdown: reports/larkspur-sleep-co-insights.md
      json: reports/larkspur-sleep-co-insights.json
       csv: reports/larkspur-sleep-co-reviews-tagged.csv
```

👉 **[See a full example report](examples/larkspur-sleep-co-insights.md)**

### Try it in your browser

`web/index.html` is a standalone app version: drop in a reviews CSV or a post-purchase survey export and it runs the same analysis live, with no install and no server (your file never leaves the page). It opens with demos built on the fictional Larkspur brand: sample reviews and a sample post-purchase survey.

To host it for free, turn on **GitHub Pages** (Settings → Pages → Deploy from a branch → `main` / `(root)`). The app will be live at `https://<your-username>.github.io/consumer-insight-agent/web/`. To run it locally: `python -m http.server -d web`, then open http://localhost:8000.

---

## Why I built this

I'm a media buyer. Most of my job happens inside Meta and Google Ads, but the biggest performance swings rarely come from bid strategies or campaign structure. They come from **creative that says the right thing to the right person**. The fastest way to find "the right thing" is to listen to customers who already bought.

Reviews are the most underused research asset in DTC. They contain:

- the **real reason** people buy (often not the one in the brand deck),
- the **exact language** that makes ads feel native instead of written by a marketer,
- the **doubts** that kill conversion if your ads and landing page don't answer them,
- and the **operational problems** that no amount of ad spend will fix.

This project turns that manual "read 500 reviews and take notes" exercise into a repeatable process.

## What it does

| Output | Question it answers | How it's used |
|---|---|---|
| **Purchase motivations** | Why do people buy? | Lead angles for new creative |
| **Objections** | What almost stopped them? | Objection-handling ads, landing page FAQs, offer design |
| **Pain points** | What goes wrong after purchase? | Pre-empting complaints, flagging ops issues |
| **Sentiment** | How do customers feel overall, and about each theme? | Prioritizing, tracking over time |
| **Audience segments** | Which groups of buyers talk about the product the same way? | Personas, audience-specific creative, UGC casting |
| **Messaging territories** | What should we test first? | Ranked creative brief with customer language to borrow |
| **Fix before you scale** | What can't ads solve? | Conversations with the client about ops/CX |

Every insight links back to verbatim customer sentences, so nothing in the report is made up.

## How it works

```
reviews.csv ─► clean & scrub PII ─► sentiment ─► theme tagging ─► segments ─► territories ─► report
                 (loader.py)      (sentiment.py)  (extract.py)  (segments.py) (messaging.py) (report.py)
                                                                                  │
                                                     optional: Claude strategist read (llm.py)
```

1. **Load & clean:** accepts CSV/JSON/JSONL exports with flexible column names (`review`, `body`, `stars`, `rating`...). Removes duplicates and scrubs emails, phone numbers and links.
2. **Sentiment:** VADER text sentiment blended 50/50 with the star rating. Text alone misses sarcasm and mixed reviews; stars alone miss *what* people feel strongly about.
3. **Theme extraction:** each review is split into sentences and tagged against a taxonomy of pain points, motivations and objections. Pain points only count in negative contexts ("fast shipping!" isn't a shipping complaint).
4. **Segmentation:** TF-IDF + k-means clusters reviewers by vocabulary, then labels each cluster by its dominant motivation and sentiment (Advocates / Fence-sitters / Detractors).
5. **Messaging territories:** themes are mapped to ad angles and ranked by **reach × emotional intensity**:
   - motivations → *Lead with*
   - objections → *Handle the objection*
   - fixable pain points (fit, price perception, expectations) → *Pre-empt the complaint*
   - operational pain points (shipping, quality, service) → *Fix before you scale*
6. **Optional LLM layer:** with `--llm`, Claude reads a sentiment-stratified sample and adds a strategist summary, persona descriptions, ready-to-test hooks and the themes keyword matching missed.

## Quick start

```bash
git clone https://github.com/<your-username>/consumer-insight-agent.git
cd consumer-insight-agent
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

cia analyze data/sample_reviews.csv --brand "Larkspur Sleep Co." --out reports/
pytest
```

### Add the Claude strategist read (optional)

```bash
pip install -e ".[llm]"
cp .env.example .env            # add your ANTHROPIC_API_KEY
export $(cat .env | xargs)
cia analyze data/sample_reviews.csv --brand "Larkspur Sleep Co." --llm
```

### Use your own data

Any CSV/JSON with a review text column works. Ratings, dates, titles and source are picked up automatically if present.

```bash
cia analyze path/to/reviews.csv --brand "Your Brand" --segments 4
```

### Adapt it to a category

The default taxonomy is tuned for general DTC. For a different category, pass your own:

```bash
cia analyze reviews.csv --brand "Glow Co." --taxonomy examples/taxonomy_skincare.json
```

### Survey mode: post-purchase surveys

Reviews tell you what people think *after* using the product. Post-purchase surveys ("How did you hear about us?", "What almost stopped you?") tell you what got them to buy, which makes them the most honest acquisition data a DTC brand owns. Survey mode reads multiple-choice exports from Fairing, KnoCommerce, Typeform or Google Forms. You tell it which column answers which question:

```bash
cia survey responses.csv --brand "Your Brand" \
  --col "channel=How did you hear about us?" \
  --col "influence=What most influenced your decision?" \
  --col "trigger=What made you buy now?" \
  --col "objection=What was your biggest concern?" \
  --col "timing=When did you first hear about us?" \
  --col "payment=How did you pay?" \
  --anonymize anon.json        # optional: rewrite brand + labels for sharing
```

Want to try it without client data? `data/sample_survey.csv` is a synthetic 320-response survey for the fictional Larkspur brand (regenerate it with `python scripts/make_sample_survey.py`). It deliberately includes the mess real exports have: junk answers, write-ins with names in them, abandoned surveys, and email/order-number columns the tool should never read.

The report includes self-reported attribution, the consideration window (for setting retargeting and attribution windows), a **concerns-by-channel** cross-tab (so Facebook-group traffic and Google traffic get different creative), and ranked messaging territories.

Privacy is built in: only the columns you assign are read, answers given by fewer than 5 people are pooled and never printed (one-off write-ins are where personal details hide), and `--anonymize` rewrites labels so a report can be shared without naming the client.


### Use it from Python

```python
from consumer_insight_agent import run_analysis
from consumer_insight_agent.report import to_markdown

report = run_analysis("data/sample_reviews.csv", brand="Larkspur Sleep Co.")
print(report.territories[0].name, report.territories[0].customer_language)
```

## Outputs

- `*-insights.md`: the human-readable brief (shareable with a client or creative team)
- `*-insights.json`: structured output for dashboards or other tools
- `*-reviews-tagged.csv`: every review with its sentiment and tagged themes, ready to pivot in Sheets

## Data ethics

- **Use only data you're allowed to use:** your own store's reviews, a client's exports, survey data with consent, or public reviews where the platform's terms allow it. This repo deliberately ships **no scraper**.
- **PII is scrubbed** before analysis and before anything is sent to an API.
- **The sample dataset is synthetic.** `data/sample_reviews.csv` was written for this demo about a fictional brand (Larkspur Sleep Co.). It is not real customer data.

## Limitations & roadmap

Keyword-based tagging finds what the taxonomy tells it to look for, so treat the output as a **hypothesis to validate with creative tests**, not a final answer. That's also why the LLM layer exists.

- [ ] Track theme share over time (is "shipping" getting worse?)
- [ ] Competitor comparison mode (your reviews vs. theirs)
- [ ] Link territories to ad performance data (which angles actually converted)
- [ ] Simple Streamlit UI for non-technical teammates

## Project structure

```
src/consumer_insight_agent/
  loader.py      # load, normalize columns, dedupe, scrub PII
  sentiment.py   # VADER + star-rating blend
  taxonomy.py    # pain points, motivations, objections + territory playbook
  extract.py     # sentence-level theme tagging with evidence
  segments.py    # TF-IDF + k-means audience segments
  messaging.py   # territory ranking and ops flags
  llm.py         # optional Claude strategist read
  report.py      # Markdown / JSON / CSV outputs
  survey.py      # survey mode: post-purchase survey analysis
  cli.py         # `cia analyze ...` / `cia survey ...`
tests/           # pytest suite
data/            # synthetic sample reviews + survey
scripts/         # sample data generator
examples/        # example report + custom taxonomy
```

## License

MIT
