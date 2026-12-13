# Airline Passenger Rights Assistant (in progress)

An assistant that answers travelers' questions about their rights when a flight is cancelled, delayed or oversold, a bag is lost, or they need disability assistance. It answers from the U.S. Department of Transportation's federal rules (14 CFR Parts 250, 254, 259, 260 and 382), cites the section behind each answer, and says where to complain. It uses public rules only, with no personal data, and gives general information, not legal advice.

## Status

- [x] Stage 1: Requirements and user stories ([docs/requirements.md](docs/requirements.md), [docs/user_stories.md](docs/user_stories.md))
- [x] Stage 2: Download the rules and record their dates (`src/download.py`, which writes [data/sources.csv](data/sources.csv); the XML files themselves aren't in the repo)
- [x] Stage 3: Extract text and split it by section (`src/prepare.py`: 114 sections, 212 chunks of up to 300 words, each tagged with its section and latest change)
- [x] Stage 4: Keyword search (`src/search.py`: BM25 over each chunk's heading path and text)
- [ ] Stage 5: LLM answers with citations
- [ ] Stage 6: Test set and scores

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
