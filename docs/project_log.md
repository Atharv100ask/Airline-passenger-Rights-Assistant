# Project log

What changed from the original plan, and the problems hit at each stage. Updated at the end of every stage, in the same commit as that stage's work.

## Changes to the original plan

| Stage | Original plan | Change | Why |
|---|---|---|---|
| 1 | Load Parts 250, 259 and 260 first; add disability rights (382) and baggage (254) later | All five parts in version 1 | The first three parts have only 32 sections. With so little text, keyword search would find the right section almost every time, and the keyword-vs-embedding comparison wouldn't show much. Part 382 adds 76 sections and questions that are easy to answer wrongly. |
| 1 | Score answers on accuracy, citations and declines | Added two measures: next steps (FR-9) and reading level (FR-10) | The users are travelers, not staff. An answer they can't act on or can't read fails them even when it's correct. |
| 1 | Check answers against DOT's consumer pages | Those pages are kept out of the assistant | If the assistant searched the answer key, the test would only check that it can copy. |

## Problems and fixes

### Stage 1: Requirements and user stories

- **The rules' reach varies by part.** Parts 250 and 259 cover only aircraft with 30 or more seats; Part 250 covers only flights that start in the U.S.; Part 382 covers U.S. airlines everywhere but foreign airlines only on flights that start or end in the U.S. A correct-sounding answer can be wrong for a given flight, so FR-11 asks the answer to say who a rule covers, and the test set will include such questions.
- **Stories are drafts.** The 14 stories need rewriting in my own words in Jira before they count as mine; `docs/user_stories.md` and `jira/user_stories.csv` will then be updated to match.
