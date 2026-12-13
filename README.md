# Airline Passenger Rights Assistant (in progress)

An assistant that answers travelers' questions about their rights when a flight is cancelled, delayed or oversold, a bag is lost, or they need disability assistance. It answers from the U.S. Department of Transportation's federal rules (14 CFR Parts 250, 254, 259, 260 and 382), cites the section behind each answer, and says where to complain. It uses public rules only, with no personal data, and gives general information, not legal advice.

## Status

- [x] Stage 1: Requirements and user stories ([docs/requirements.md](docs/requirements.md), [docs/user_stories.md](docs/user_stories.md))
- [x] Stage 2: Download the rules and record their dates (`src/download.py`, which writes [data/sources.csv](data/sources.csv); the XML files themselves aren't in the repo)
- [x] Stage 3: Extract text and split it by section (`src/prepare.py`: 114 sections, 212 chunks of up to 300 words, each tagged with its section and latest change)
- [x] Stage 4: Keyword search (`src/search.py`: BM25 over each chunk's heading path and text)
- [x] Stage 5: LLM answers with citations (`src/answer.py`: an open model on Groq answers from the search results, with fixed wording for declines and next steps; not yet run with a real API key)
- [ ] Stage 6: Test set and scores (built: 20 draft questions in [eval/questions.csv](eval/questions.csv), a [test plan](docs/test_plan.md) and `src/run_tests.py`; waiting for the questions to be checked by hand before the first run)
- [ ] Stage 7: Compare search setups and a plain LLM (in progress: keyword, embedding, hybrid and reranked search in `src/retrieval.py`, compared by `src/compare_search.py`; plain-LLM baseline not built yet)

Changes to the original plan and problems hit at each stage are recorded in [docs/project_log.md](docs/project_log.md).

## Run it

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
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

## Run the test set

After every question in `eval/questions.csv` has been checked by hand and marked `checked = yes`:

```bash
.venv/bin/python src/run_tests.py
```

A run takes about 10 minutes on Groq's free tier. It writes `results/run_<date-time>.csv` and a scoring sheet (`.xlsx`): fill in the `hand_score` column, and the Summary tab shows every measure against its target. Add `--search-only` to score search alone, with no model calls.

## Compare search setups

```bash
.venv/bin/python src/compare_search.py
```

Searches every answer question with keyword, embedding, hybrid and reranked search and prints which setups found an expected section in the top 5. The embedding and reranking models (about 200 MB) download on first use and run locally, with no API calls. To answer with a different setup: `src/answer.py "question" --setup reranked`, or `src/run_tests.py --setup reranked`.
