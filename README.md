# Airline Passenger Rights Assistant (in progress)

An assistant that answers travelers' questions about their rights when a flight is cancelled, delayed or oversold, a bag is lost, or they need disability assistance. It answers from the U.S. Department of Transportation's federal rules (14 CFR Parts 250, 254, 259, 260 and 382), cites the section behind each answer, and says where to complain. It uses public rules only, with no personal data, and gives general information, not legal advice.

## Status

- [x] Stage 1: Requirements and user stories ([docs/requirements.md](docs/requirements.md), [docs/user_stories.md](docs/user_stories.md))
- [x] Stage 2: Download the rules and record their dates (`src/download.py`, which writes [data/sources.csv](data/sources.csv); the XML files themselves aren't in the repo)
- [x] Stage 3: Extract text and split it by section (`src/prepare.py`: 114 sections, 212 chunks of up to 300 words, each tagged with its section and latest change)
- [x] Stage 4: Keyword search (`src/search.py`: BM25 over each chunk's heading path and text)
- [x] Stage 5: LLM answers with citations (`src/answer.py`: an open model on Groq answers from the search results, with fixed wording for declines and next steps)
- [x] Stage 6: Test set and scores (20 hand-checked development questions in [eval/questions.csv](eval/questions.csv), 40 held-out questions kept for the final run in [eval/heldout_questions.csv](eval/heldout_questions.csv), a [test plan](docs/test_plan.md) and `src/run_tests.py`)
- [ ] Stage 7: Compare search setups and a plain LLM (in progress: keyword, embedding, hybrid and reranked search in `src/retrieval.py`, compared by `src/compare_search.py`; plain-LLM baseline in `src/baseline.py`; final runs of both on the held-out set are in `results/heldout_*`, waiting for hand scores)
- [x] Stage 8: Findings memo ([docs/findings_memo.md](docs/findings_memo.md))
- [x] Stage 9: Demo page (`app.py`, Streamlit), live at https://flyer-rights.streamlit.app/

Changes to the original plan and problems hit at each stage are recorded in [docs/project_log.md](docs/project_log.md).

## Run it

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python src/download.py --date 2026-12-10
```

This saves the five parts as XML in `data/raw/` and records them in `data/sources.csv`. Leave out `--date` to get eCFR's latest version.

Then split the rules into chunks, try a search, and run the automated checks:

```bash
.venv/bin/python src/prepare.py
.venv/bin/python src/search.py "My flight was cancelled. Do I get my money back?"
.venv/bin/python -m pytest
```

This writes `data/processed/chunks.jsonl` (one chunk per line) and `data/processed/sections.csv` (one row per section, for checking).

## Ask a question

Answers need a Groq API key. Copy `.env.example` to `.env` and put your key after `GROQ_API_KEY=`, then:

```bash
.venv/bin/python src/answer.py "My flight was cancelled. Do I get my money back?"
```

Add `--show-passages` to see the rule text the answer was based on. Each question is added to `logs/answers.csv`, which opens in Excel.

## Try the demo page

Live at https://flyer-rights.streamlit.app/ (Streamlit Community Cloud). To run it locally:

```bash
.venv/bin/streamlit run app.py
```

It opens a page with a question box, example questions and the answer with its sources. It uses the same key as above (from the environment, `.env`, or Streamlit secrets) and the tested assistant: keyword search with question rewriting. Questions aren't logged. When Groq's free daily limit runs out (about 45 questions a day at roughly 4,100 tokens each, shared by everyone using the page), it says so instead of showing an error.

To host it on Streamlit Community Cloud, point a new app at this repository with `app.py` as the main file, and add `GROQ_API_KEY = "..."` under the app's Secrets settings. Never commit the key. Streamlit Community Cloud installs `requirements.txt`, which lists only what the page needs; `requirements-dev.txt` adds the test tools and the embedding library for local work.

## Run the test set

After every question in `eval/questions.csv` has been checked by hand and marked `checked = yes`:

```bash
.venv/bin/python src/run_tests.py
```

A run takes about 10 minutes on Groq's free tier. It writes each question's result to `results/<run name>.csv` as it goes, then a scoring sheet (`.xlsx`): fill in the `hand_score` column, and the Summary tab shows every measure against its target. If a run stops early (Ctrl-C, or Groq's daily limit), it keeps what it has and prints the command to continue it, which adds `--resume results/<run name>.csv`. Add `--search-only` to score search alone, with no model calls.

## Compare search setups

```bash
.venv/bin/python src/compare_search.py
```

Searches every answer question with keyword, embedding, hybrid and reranked search and prints which setups found an expected section in the top 5. The embedding and reranking models (about 200 MB) download on first use and run locally, with no API calls. To answer with a different setup: `src/answer.py "question" --setup reranked`, or `src/run_tests.py --setup reranked`.

## Compare with a plain LLM

```bash
.venv/bin/python src/run_tests.py --baseline
```

Sends the 15 answer questions to the same model with the same writing instructions but no rule text, and scores the answers the same way, so the scores show whether giving the model the rules helps. It also counts answers that cite a section number that doesn't exist. To try one question: `src/baseline.py "question"`.
