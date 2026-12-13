# Project log

What changed from the original plan, and the problems hit at each stage. Updated at the end of every stage, in the same commit as that stage's work.

## Changes to the original plan

| Stage | Original plan | Change | Why |
|---|---|---|---|
| 1 | Load Parts 250, 259 and 260 first; add disability rights (382) and baggage (254) later | All five parts in version 1 | The first three parts have only 32 sections. With so little text, keyword search would find the right section almost every time, and the keyword-vs-embedding comparison wouldn't show much. Part 382 adds 76 sections and questions that are easy to answer wrongly. |
| 1 | Score answers on accuracy, citations and declines | Added two measures: next steps (FR-9) and reading level (FR-10) | The users are travelers, not staff. An answer they can't act on or can't read fails them even when it's correct. |
| 1 | Check answers against DOT's consumer pages | Those pages are kept out of the assistant | If the assistant searched the answer key, the test would only check that it can copy. |
| 2 | Download the rules by hand and record them | `src/download.py` downloads all five parts from the eCFR API for a given date and writes `data/sources.csv` | Re-downloading before each test run (a risk mitigation in the requirements) becomes one command, and anyone can get the same files. |

## Problems and fixes

### Stage 1: Requirements and user stories

- **The rules' reach varies by part.** Parts 250 and 259 cover only aircraft with 30 or more seats; Part 250 covers only flights that start in the U.S.; Part 382 covers U.S. airlines everywhere but foreign airlines only on flights that start or end in the U.S. A correct-sounding answer can be wrong for a given flight, so FR-11 asks the answer to say who a rule covers, and the test set will include such questions.
- **Stories are drafts.** The 14 stories need rewriting in my own words in Jira before they count as mine; `docs/user_stories.md` and `jira/user_stories.csv` will then be updated to match.

### Stage 2: Download the rules

- **eCFR refused plain requests.** The first download returned an error instead of XML: the API requires compressed responses. The script now asks for gzip and unzips the reply.
- **DOT's consumer pages block scripts.** Every page tried returned "403 Forbidden" to an automated request. They're only the answer key, which is checked by hand in a browser in stage 6, so nothing is downloaded from DOT. Their exact addresses get confirmed then.
- **Downloads are repeatable.** Downloading the rules as of 2026-12-10 a second time gave byte-for-byte the same files, so `data/sources.csv`'s checksums identify the version used.
- **Part 382's appendices aren't rules text.** Appendix A is two images of the complaint-data form airlines file with DOT, and Appendix B is a table matching old section numbers to new ones. Stage 3 decides what to do with them.
- **Result:** 5 files, 337 KB of XML in total, rules as of 2026-12-10.
