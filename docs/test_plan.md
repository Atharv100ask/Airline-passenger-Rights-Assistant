# Test plan

How the assistant is tested against the acceptance targets in [requirements.md](requirements.md) section 8.

## 1. The test set

[eval/questions.csv](../eval/questions.csv) holds 20 questions: 15 the assistant should answer and 5 it should decline. Each row lists:

| Column | Meaning |
|---|---|
| `kind` | `answer` or `decline` |
| `expected_status` / `expected_decline_reason` | What the assistant should do |
| `expected_sections` | Sections that answer the question. Any one of them counts for search hit rate and citation accuracy. |
| `key_points` | What a fully correct answer must say, each with the rule it comes from |
| `next_steps_expected` | `yes` when the question is about something that went wrong, so the answer must give the complaint route (FR-9) |
| `checked` | `yes` once a person has checked the row against the rule text and DOT's consumer pages |

**The held-out set.** [eval/heldout_questions.csv](../eval/heldout_questions.csv) holds 40 more questions (32 to answer, 8 to decline) with the same columns, also checked by hand. They are kept for the final official run and not run before it, not even search-only or as a trial, so they show whether changes made while building carry over to questions nobody tuned against. All trial runs use `eval/questions.csv`.

**How the questions were written**
- Drafted by an AI model other than the one being tested, then checked by hand: every expected section and key point against the rule text, and the answer against DOT's consumer pages.
- Worded the way a traveler would ask, not in the rules' language, so keyword search isn't favored.
- Chosen by topic, not by section: Part 382 is two-thirds of the text, so drawing evenly from sections would make most questions about disability rights. The set covers refunds, bumping, tarmac delays, the 24-hour rule, bag fees, paid services, lost bags and disability assistance.
- Two questions test who a rule covers (FR-11): a 20-seat plane (A05) and a foreign airline's flight between two foreign cities (A04).
- None of these questions were used while building the assistant. The smoke checks in `tests/` use the rules' own wording and are separate.
- **Freeze before running.** Once the set has been run, questions aren't reworded to improve scores. A question found to be wrong is fixed and the reason recorded in `notes`, and the run is repeated.

## 2. Measures

| Measure | How it's scored | Scored by | Target |
|---|---|---|---|
| Search hit rate | An expected section is among the top 5 search results. Applicability sections added as context don't count. | Script | 80% (12 of 15; 26 of 32) |
| Answer accuracy | `correct`: states every key point and nothing wrong. `partly`: right direction, but misses a key point or condition. `wrong`: incorrect or misleading, or declined or "not found" when it should have answered. Only `correct` counts. | Person, in the scoring sheet | 73% (11 of 15; 24 of 32) |
| Citation accuracy | The answer cites at least one expected section. Citations of sections that weren't sent are listed separately. | Script | 87% (13 of 15; 28 of 32) |
| Correct declines | A decline question was declined. Whether the reason matches is shown too. | Script | 100% |
| Wrong declines | An answer question was declined. | Script | At most 7% (1 of 15; 2 of 32) |
| Next steps | For answer questions marked `next_steps_expected = yes`, the reply shows the complaint route. | Script | All of them |
| Reading level | Median Flesch-Kincaid grade of the answers, with citations removed. | Script | 8 or lower |

Answer accuracy is judged against the key points, not against how the answer is worded. An extra true detail doesn't count against an answer; an extra wrong one does.

## 3. Running the test

```bash
.venv/bin/python src/run_tests.py
```

- **Questions:** the runner refuses to start until every question is marked `checked = yes`. `--trial` runs anyway for a quick look; its files are named `trial_...` and marked in the sheet, and they don't count toward the targets.
- **Rate limits:** it pauses between questions to stay under Groq's free-tier limit (about 2 questions a minute), and waits and retries when the limit is hit. A 20-question run takes about 10 minutes.
- **Output:** each run writes `results/<run name>.csv`, one row per question as soon as it's answered, and, once every question has a row, a scoring sheet, `results/<run name>.xlsx`. Fill in the `hand_score` column in the sheet; the Summary tab then shows every measure against its target.
- **Search only:** `--search-only` scores search hit rate without calling the model. It's free and instant, which is useful for the stage 7 search comparison.
- **Stopping and resuming:** Ctrl-C, or a rate limit that isn't lifted, stops the run and keeps every row written so far; no scoring sheet is written until the run is complete. The runner prints the command that continues it: the same options plus `--resume results/<run name>.csv`. Resuming skips questions that already have a row, tries again any that ended in an error, appends to the same file and keeps the run's name and date-time. It refuses a file whose question set, search setup or mode (baseline, no rewriting, trial) doesn't match the options given.
- **A resumed run counts as one run** only if nothing that affects answers changed in between: the code (`git log` shows no new commits to `src/`), the model, and the question file. If something did change, the run is started again from the beginning, and the stopped one is kept and noted, not reported.
- **Plain-LLM baseline:** `--baseline` sends only the answer questions to the same model with no rule text and writes `results/<set>_baseline_<date-time>`. Its sheet scores answer accuracy (by hand), citation accuracy, made-up citations and reading level; the assistant's targets are shown for comparison only. Score its answers against the same key points as the assistant's, ideally without first looking at which answer came from which.

## 4. Reporting

Each run's sheet is kept in `results/`, so every reported number can be traced to a run. Targets are shares of the questions run (requirements section 8), and the runner works out the target count for each set. Results are reported as counts with the percentage beside them (for example, 26 of 32, 81%), since with this few questions a percentage alone suggests more precision than there is. A difference of 2 or 3 questions between two runs can be chance.
