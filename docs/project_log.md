# Project log

What changed from the original plan, and the problems hit at each stage. Updated at the end of every stage, in the same commit as that stage's work.

## Changes to the original plan

| Stage | Original plan | Change | Why |
|---|---|---|---|
| 1 | Load Parts 250, 259 and 260 first; add disability rights (382) and baggage (254) later | All five parts in version 1 | The first three parts have only 32 sections. With so little text, keyword search would find the right section almost every time, and the keyword-vs-embedding comparison wouldn't show much. Part 382 adds 76 sections and questions that are easy to answer wrongly. |
| 1 | Score answers on accuracy, citations and declines | Added two measures: next steps (FR-9) and reading level (FR-10) | The users are travelers, not staff. An answer they can't act on or can't read fails them even when it's correct. |
| 1 | Check answers against DOT's consumer pages | Those pages are kept out of the assistant | If the assistant searched the answer key, the test would only check that it can copy. |
| 2 | Download the rules by hand and record them | `src/download.py` downloads all five parts from the eCFR API for a given date and writes `data/sources.csv` | Re-downloading before each test run (a risk mitigation in the requirements) becomes one command, and anyone can get the same files. |
| 3 | Split the text into chunks of up to 300 words | Read sections straight from the XML's structure, then split each into chunks of up to 300 words | eCFR marks every section, so nothing has to be found by matching headings, as it would in a PDF. |
| 3 | Load every section and appendix | Part 382's two appendices are left out | Appendix A is only images of a reporting form, and Appendix B maps old section numbers to new ones. Neither answers a traveler's question, and B would add noise to search. |
| 4 | Keyword search (BM25) over each chunk's text | BM25 over the heading path plus the text, with word stems and no synonym list | The heading path names the topic ("Refunding fare for flights cancelled...") more directly than the text often does. A synonym list would make keyword search look better than it is before the stage 7 comparison. |
| 5 | Send the top 5 search results to the model | Also send the first chunk of each matching part's "who this applies to" section | Search rarely returns those sections, and FR-11 needs them: without 250.2 the model can't know bumping rules cover only aircraft with 30 or more seats. |
| 5 | The model writes the whole reply | The model writes only the answer and sets flags; declines, "not found", next steps, sources and the disclaimer are fixed text added by code | Fixed wording can be checked once against the rules and can't drift between runs. It also makes the scoring of declines and next steps unambiguous. |
| 6 | Score every measure by hand in Excel | The runner scores six measures by script; only answer accuracy is scored by hand, against key points written into the test set before any run | Script scoring gives the same result every time and is quick to rerun for stage 7's comparisons. Hand scoring stays where judgment is needed, and the key points fix the standard before the answers are seen. |
| 6 | One test set of 20 questions | 20 development questions (`eval/questions.csv`) for trial runs, plus 40 held-out questions (`eval/heldout_questions.csv`: 32 to answer, 8 to decline) kept for the final official run | 15 answer questions couldn't separate the four search setups: they scored 10 to 11 of 15, and one question is noise. And the development questions have been seen during building, so they can't show whether changes carry over to new questions. |
| 7 | Compare keyword and embedding search | Compare four setups: keyword, embedding, hybrid (both lists merged with reciprocal rank fusion) and reranked (a reranking model re-scores hybrid's top 20 and keeps the best 5) | Hybrid is the usual design in production retrieval and adds little code once both searches exist. Reranking is the most common next step for improving RAG search, and it targets the stage 4 misses where the right section ranks just outside the top 5; a small reranking model runs locally, with no API cost. With only 114 sections it may not help, and that would be reported too. With 15 answer questions, a difference of 2 or 3 questions is noise, so the results decide what gets claimed. |
| 7 | A reranking model, unspecified | Small general-purpose models that run on the laptop through fastembed: BAAI/bge-small-en-v1.5 for embeddings and Xenova/ms-marco-MiniLM-L-12-v2 for reranking | No API key or cost, about 200 MB in all, fast on a laptop. Larger models exist, but trying several and keeping the best on 15 questions would tune the choice to this test set. |
| 7 | Plain-LLM baseline: the same model with no passages, scored the same way | Same writing instructions as the assistant, answer questions only, plus a made-up-citation count | Keeping the instructions the same means the only difference measured is the rule text. Decline questions test the assistant's scope rules, which a plain LLM doesn't have. Citation accuracy alone can't tell a right section from a guessed one, and a plain LLM can cite section numbers that don't exist, so those are counted separately. |
| 6 | Acceptance targets as counts for 20 questions (12, 11 and 13 of 15; 5 of 5; at most 1 wrong decline) | The same targets as shares of the questions run: 80%, 73%, 87%, 100% and at most 7%. Held-out targets: 26, 24 and 28 of 32; 8 of 8; at most 2 wrong declines | The held-out set has 32 answer and 8 decline questions, so counts out of 15 don't apply. The shares are the original counts as exact fractions, so the bar didn't move: the development targets come out the same, and a held-out count must reach the same share (23 of 32 is 71.9%, short of 11 of 15, so the target is 24). Restated before the held-out run, not after. |
| 6 | Write all results when a run ends | Write each question's row as soon as it's answered, and continue a stopped run with `--resume` | The held-out run needs about a full day of Groq's free token limit, so it may have to be split across two days. Before this change, a run stopped by Ctrl-C lost every answer, and one stopped by the rate limit could only be started again from the beginning. |

## To do

- ~~**Wait and retry when Groq's rate limit is hit.**~~ Done in stage 6: the Groq client waits the time the server asks for (up to 60 seconds) and retries up to 5 times; the test runner also pauses 25 seconds between questions and, if the limit still isn't lifted, waits a minute and tries twice more before saving what it has.
- **Budget test runs.** One 20-question run takes about 10 minutes and a third of the daily token limit; stage 7's comparisons (four search setups plus the plain-LLM baseline, about 75 to 100 questions) take about two days' limit, so spread them out. Search hit rate needs no model call and can be compared any time.
- **Use a project-only Groq key.** Create a key just for this project in the Groq console, so it can be deleted without affecting anything else. Replace it if it's ever pasted anywhere public.
- **Before any public demo (stage 9):** keep the key in the host's secret settings, never in the code; cap questions per visitor (about 10); consider a shared password; reject very long questions; show "busy, try again in a minute" when the rate limit is hit; log no visitor details.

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

### Stage 3: Extract text and split it by section

- **There's no revision number per section.** The rules don't have one. Each section instead ends with a source note listing the Federal Register issues that created and changed it, e.g. "[... 86 FR 2538, Jan. 13, 2021; 89 FR 84818, Oct. 24, 2024]". The script keeps the citation with the latest date as the section's latest change (FR-7).
- **41 of 114 sections have no source note of their own.** For those, the part's source note applies (for most of Part 382, the 2008 rule). Each chunk records whether its date came from the part's note, since that date says when the part was issued, not necessarily when the section last changed.
- **Example labels ran into their text.** "Example 1 to paragraph (b):" was joined to the next word with no space. Fixed by joining an example's label and text with a space.
- **Nothing is lost.** For every section, the words kept equal the words in the section's text, minus its heading, source note and approval note (a check run by hand during this stage).
- **Part 382 is two-thirds of the text.** It has 76 of the 114 sections and 145 of the 212 chunks, so a test set drawn evenly from sections would mostly ask about disability rights. Stage 6 should pick questions by topic, not by section.
- **Result:** 114 sections, 212 chunks, 17 to 299 words each (median 228). Every chunk has a citation and a latest-change date. 8 automated checks pass.

### Stage 4: Keyword search

- **Everyday words miss the rules' words.** "My bag was lost on a domestic flight. What is the most the airline has to pay?" doesn't find the liability limit (14 CFR 254.4): the rule says "liability", not "pay", and the top 5 are about refunding bag fees (260.5). "How long can they keep us on the plane on the tarmac?" ranks 382.45 first on the word "keep" alone, because the rules say "aircraft", not "plane"; the tarmac-delay section (259.4) comes third. Not fixed on purpose: this is the gap the stage 7 embedding comparison is meant to measure.
- **Long sections about who a rule applies to rank high.** "My flight was cancelled. Do I get my money back?" finds the refund rule (260.6) second, but 382.7 (who the disability rules apply to) takes 2 of the 5 places because it discusses flights at length.
- **Search always returns something.** "Does Delta give meal vouchers for a 2-hour delay?" returns refund and passenger-rights-summary sections. Declining out-of-scope questions is stage 5's job, not search's.
- **One section can fill most of the results.** 260.5 took 4 of 5 places for the lost-bag question. As before, a limit per section is something to compare in stage 7.
- **The smoke checks use the rules' own wording,** so they only show that search works at all. Those questions stay out of the stage 6 test set.
- **Result:** 212 chunks indexed in about 0.6 seconds; about 0.2 ms per question. 18 automated checks pass (10 for search).

### Stage 5: LLM answers with citations

- **First real run (2026-12-13).** "My flight was cancelled. Do I get my money back?" cited 14 CFR 260.6 correctly but left out that not responding to an offer also triggers a refund (260.6(a)(2)(iii)) and who the rule covers (FR-11), and cited the section only in the sources list, not inline. "Does Delta give meal vouchers for a 2-hour delay?" was declined correctly. About 2,800 to 3,200 input and 260 to 550 output tokens, under $0.001 and 2 seconds per question.
- **The rules contain an outdated DOT web address.** 14 CFR 382.159 still tells people to complain at airconsumer.ost.dot.gov. The next steps name DOT's Aviation Consumer Protection office instead of giving an address from the rules.
- **The model could cite a section it wasn't given,** for example from its general knowledge. The citation check flags such sections on screen and in the log (`unsupported_citations`) instead of hiding them, so they count against citation accuracy in stage 6.
- **Next steps are shown whenever the question is about something that went wrong,** even when the question is declined (for example, "Should I sue the airline over my cancelled flight?"). Contacting the airline and DOT is still useful advice there.
- **Only the first chunk of 382.7 is added.** It has three chunks; the first covers both U.S. and foreign airlines. Adding all three would make every disability question's request about 500 words longer.
- **Model and settings:** `openai/gpt-oss-120b` (an open-weight model) on Groq, with strict JSON output: the reply is guaranteed to match the schema. Chosen over a paid API to keep test runs free on Groq's free tier. Groq has no automatic retry on another model if the model declines, so a cut-off or empty reply shows as an error and is logged. The model can be changed with `ANSWER_MODEL` in `.env`.
- **Estimated cost:** a request is about 2,500 to 2,700 input tokens. At Groq's published on-demand prices for this model that is well under 1 cent per question, far inside the 5-cent target (NFR-3), and nothing on the free tier. The log records tokens and estimated cost for every question.
- **Result:** `src/answer.py` answers one question per run and appends it to `logs/answers.csv`. 32 automated checks pass (14 for answers).

### Stage 6: Test set and scores

- **The questions aren't checked yet.** The 20 questions in `eval/questions.csv` were drafted by an AI model other than the one being tested, with expected sections and key points taken from the rule text. Until a person checks each one against the rules and DOT's consumer pages and marks it `checked = yes`, the runner refuses to start. **Open:** the hand check, then the first run.
- **No results were looked at before the check.** Not even search hit rate, which costs nothing to compute. Seeing results first would make it tempting to reword questions until they pass.
- **Questions were chosen by topic.** As stage 3 warned, drawing evenly from sections would make two-thirds of the questions about disability rights. The 15 answer questions cover refunds (4), bumping (2), tarmac delays (2), the 24-hour rule, lost bags and disability assistance (5, one of them about who Part 382 covers).
- **Some questions are traps on purpose.** A04 asks whether U.S. disability rules cover a foreign airline's Paris-Rome flight: the right answer is "no" with a citation, and declining it as another country's rules is scored wrong. A11's $4,700 is the lowest limit an airline may set, not a payment owed. A03's dollar amounts are adjusted for inflation, so the hand check should confirm DOT's bumping page shows the same figures.
- **The scoring sheet updates itself.** The Summary tab counts from the Results tab with formulas, so filling in `hand_score` updates answer accuracy and every "Met?" cell. Reading level is computed by the script, since Excel has no reading-level formula.
- **A trial run, before the hand check.** A `--trial` option runs unchecked questions, names the files `trial_...` and marks the sheet; trial results don't count toward the targets. The first trial (`results/trial_run_20261213-1644`) scored: search hit rate 11 of 15, citation accuracy 11 of 15, correct declines 4 of 5, wrong declines 0, next steps 10 of 10, median reading grade 9.0. Answer accuracy wasn't hand-scored.
  - Three search misses are the everyday-word gap from stage 4: "most they have to pay" vs. "liability" (A11), "paperwork" for a service dog vs. "documentation" for a service animal (A13), "doctor's note" vs. "medical certificate" (A14). Each led to a citation of the wrong rule.
  - A05 (20-seat plane) missed in search, but the answer was right: 250.2 arrived as "who this covers" context, as stage 5 intended.
  - A02 (4-hour schedule change) came back "not found": the definition of a significant change (260.2) was retrieved but the refund rule (260.6) wasn't.
  - D03 (bag lost on a New York-Tokyo flight) wasn't declined; it answered about refunding the bag fee instead.
- **Decision: the official run comes last.** Trial runs will be used while the rest is built, and the official run happens once everything is finished. Since changes made after seeing trial results are tuned on these same 20 questions, a few new questions written before the official run would show whether the improvements carry over.
- **Result:** test set, test plan (`docs/test_plan.md`), runner (`src/run_tests.py`) and scoring sheet built. 38 automated checks pass (6 for the runner and the test set file); they use the fake client, so they make no API calls.

### Stage 7: Search comparison (in progress)

- **No setup beats keyword search on this trial.** Search hit rate on the 15 answer questions (`results/trial_search_compare_20261213-1655.csv`, questions not yet hand-checked): keyword 11, embedding 10, hybrid 11, reranked 11. With 15 questions, a difference of one question is noise.
- **Each setup fixes some questions and breaks others.**
  - Embedding search found the service-dog paperwork rule (A13, 382.75) that keyword search missed, but lost who Part 382 covers (A04) and the 24-hour cancellation rule (A08).
  - Hybrid got A04 back but still missed A08.
  - Reranking got both back but dropped the connection-assistance rule (A12, 382.91), ranking wheelchair-stowage sections above it.
- **Two questions fail in every setup.** A14 ("doctor's note" because of a wheelchair): the word "wheelchair" pulls every setup toward wheelchair sections, and none connects "doctor's note" with "medical certificate" (382.23). A11 (most the airline must pay for a lost suitcase): every setup goes to bag-fee refunds (260.5) instead of the liability limit (254.4).
- **A05 (20-seat plane) misses in every setup too,** but the answer still comes out right because 250.2 is added as "who this covers" context (stage 5).
- **Speed:** the first embedding run takes about 25 seconds to turn the 212 chunks into vectors; they're saved, so later runs take about a second per question. Reranking adds about a second.
- **Wording decides whether search finds a rule.** "What's the most an airline has to pay for a lost suitcase on a domestic flight?" puts the liability limit (254.4) first with reranking, because "domestic" matches the part's title ("Domestic baggage liability"). Test question A11 asks the same thing with "on a flight within the U.S." and misses in every setup. Travelers don't know the rules' vocabulary, so A11 stays as written.
- **The test set was expanded and both sets frozen.** Both sets were checked by hand: all 20 development questions and 40 new held-out questions (32 to answer, 8 to decline), each with a note on any edit. The held-out questions were drafted by an AI model and checked against the rules. They are not run at all, not even search-only or as a trial, until the final official run; all trial runs use the development set. Before that run: add a `--questions` option to `run_tests.py` and `compare_search.py` to read the held-out file, and restate the acceptance targets in requirements section 8 as percentages (80% hit rate, 73% answer accuracy, 87% citation accuracy, 100% correct declines, wrong declines at most about 7%) so they fit 32 answer questions.
- **Development run 1: keyword search, all 20 development questions** (`results/dev_run_keyword_20261213-2003`). Run after the hand check, so it isn't a trial, but it's on the development set, so it isn't the official result either. The hand check reworded most questions, so this run can't be compared with the earlier trial.

  | Measure | Result | Target |
  |---|---|---|
  | Search hit rate | 10 of 15 | 12 |
  | Citation accuracy | 11 of 15 (12 with the fixed check below) | 13 |
  | Correct declines | 3 of 5 | 5 |
  | Wrong declines | 0 of 15 | at most 1 |
  | Next steps | 10 of 10 | all |
  | Reading level (median grade) | 8.9 | 8 or lower |
  | Answer accuracy | not hand-scored yet | 11 |

  - **A03 gives the wrong compensation.** For a 3-hour-late domestic arrival it says 200% of the fare up to $1,075; the rule says 400% up to $2,150 once a domestic arrival is more than 2 hours late (250.5(a)(3)). The 200% band is for 1 to 2 hours. The right section was retrieved, so the model misread it.
  - **A11 confuses two rules.** Asked for the lowest liability limit on a lost suitcase, it answers with the bag-fee refund (260.5), because search never returned 254.4.
  - **A14 says "not found".** Search never returned the medical-certificate rule (382.23).
  - **Two declines failed.** D03 (bag lost on a New York-Tokyo trip) was answered with the bag-fee refund rule instead of being declined as international baggage, as in the trial. D05 ("will I win?") came back "not found" instead of being declined as legal advice.
  - **Reading level.** Answers about refunds and bumping ran high (grades 14 to 17 for A01-A03); most others were 7 to 9.
  - **Two bugs in the citation check, fixed.** The model listed a section as "260.5(e)", which didn't match "260.5", and wrote "§ 382.75(a)" without "14 CFR", which the check didn't see. Both now count. Re-scoring this run with the fix moves A13 to a correct citation (12 of 15), but 382.75 wasn't among its passages, so it's also flagged as cited without being sent.
- **Fixing the failures from run 1, on the development set.** Each fix targets a cause, not a single question:
  - **Chunks that start mid-paragraph lose their context.** A03 got only the second chunk of 250.5, which starts at "(1) No compensation is required..." under paragraph (b), international flights. The line saying so was in the previous chunk, so the model applied international amounts to a domestic flight. Fix: a chunk that continues a top-level paragraph now starts with that paragraph's opening words ("[Continues (b): ... foreign air transportation ...]"; 51 of 212 chunks), and search results that continue a paragraph are sent with the chunk before them. The lead line alone wasn't enough (run 2); the chunk before was (run 3).
  - **Everyday words.** A first, small model call rewrites the question in the rules' wording, and both are searched, with the lists merged. Its first version added wrong part numbers ("14 CFR Part 250 tarmac delay"), so it's now told not to include any.
  - **Declines.** The same first call decides whether to decline, before any rule text is read; rule text about bag-fee refunds had been pulling D03 into an answer.
  - **Reading level.** Asking for every condition (run 2) made answers harder to read (median grade 8.9 to 11.6). An answer above grade 8 is now rewritten more simply, and the rewrite is kept only if every number and citation survives.
  - **Robustness.** A helper call that runs out of room makes Groq return an error, which stopped run 3 the first time. Helper calls now run at low reasoning effort with more room, a failed one is skipped, and one failed question no longer ends a run.
- **Development run 2: question rewriting and lead lines** (`results/dev_run_keyword_20261213-2023`): search hit rate 12 of 15, citation accuracy 13 of 15, correct declines 4 of 5 (D03 "not found"), wrong declines 0, next steps 10 of 10, median reading grade 11.6. A03 still wrong; A11 "not found"; A13 now right.
- **Development run 3: all fixes** (`results/dev_run_keyword_20261213-2039`). **Partial: Groq's daily token limit ran out after 12 questions** (A01-A12), so the five decline questions and A13-A15 weren't run. On those 12: search hit rate 10 of 12, citation accuracy 10 of 12, next steps 8 of 8, median reading grade 5.5 (8 answers simplified).
  - A03 is now right: 400% of the fare, up to $2,150, for a domestic arrival 3 hours late.
  - A07 now includes the "begin returning to the gate within four hours" rule.
  - **New wrong decline: A08** (the 24-hour cancellation rule) was declined as one airline's policy, apparently because the question says "the airline's own site". **Open:** narrow "airline_policy" to questions about what a named or particular airline offers beyond the rules.
  - A11 is still wrong: search never finds the liability limit (254.4), so the answer describes the bag-fee refund.
- **Rate limit:** each question now makes up to three model calls, about 5,000 tokens, so a full 20-question run uses about half of Groq's free daily token limit. Three runs in one day exceeded it.
- **Development run 4: narrower airline-policy rule** (`results/dev_run_keyword_20261213-2121`, all 20 questions). "airline_policy" now covers only what a particular airline offers beyond the federal rules; mentioning "the airline" or where the ticket was bought doesn't count. Search hit rate 12 of 15, citation accuracy 12 of 15, correct declines 5 of 5, wrong declines 1 of 15, next steps 10 of 10, median reading grade 8.0. Four of the six script-scored targets are met; citation accuracy (12 of 13) and search hit rate are at or near the line.
  - **The narrower wording didn't fix A08.** It was declined again as airline policy ("there was no option to hold it without paying" reads like a question about that airline's options). Whether a question is about airline policy depends on whether the federal rules cover it, which the screening step can't see, since it runs before search. **Open:** leave "airline_policy" to the answer step, which sees the rule text (here, the 24-hour rule in 259.5), and keep only the other three declines in screening.
  - All five decline questions were declined, with the right reason.
  - Still wrong: A11 (liability limit never found; answers with the bag-fee refund) and A14 (answers "no" but cites the wheelchair-stowage rule 382.132 instead of the medical-certificate rule 382.23).
- **Development run 5, the last one** (`results/dev_run_keyword_20261213-2141`). Airline-policy declines moved from the screening step to the answer step, which sees the rule text; screening now decides only other-country, international-baggage and legal-advice declines. Every script-scored target is met: search hit rate 12 of 15, citation accuracy 13 of 15, correct declines 5 of 5, wrong declines 0, next steps 10 of 10, median reading grade 7.3. Answer accuracy still needs hand scores.
  - A08 (24-hour cancellation) is now answered correctly.
- **Stopping rule, agreed before this run: tuning stops here.** Every fix made after seeing results tunes the assistant to these 20 questions, so the assistant is now frozen. Next come the plain-LLM baseline and the final run on the held-out set. Development scores aren't reported as results.
- **Known misses, left for the memo:**
  - **A11:** asked for the lowest limit an airline may put on a lost-suitcase claim, it answers with the bag-fee refund (260.5); search never finds the liability limit (254.4).
  - **A14:** asked whether an airline may demand a doctor's note because of a wheelchair, it answers "no" for the wrong reason, citing the wheelchair-stowage rule (382.132) instead of the medical-certificate rule (382.23).
  - Both are search misses: the traveler's words don't match the rules' words, and neither question rewriting nor the other search setups found these sections.
  - **A15:** says the airline "must pay the original purchase price" for a damaged wheelchair; the rule says compensation is *based on* that price, which isn't the same for partial damage. To be weighed in the hand scores.
- **Plain-LLM baseline built** (`src/baseline.py`, `run_tests.py --baseline`). The same model gets the same writing instructions with no rule text; the frozen assistant's code wasn't changed.
- **Baseline on the development set** (`results/dev_baseline_20261213-2305`, the 15 answer questions), beside development run 5:

  | Measure | Plain LLM | Assistant (run 5) |
  |---|---|---|
  | Citation accuracy | 2 of 15 | 13 of 15 |
  | Made-up citations (section doesn't exist) | 3 answers | none possible: citations are checked against the passages sent |
  | Reading level (median grade) | 7.8 | 7.3 |
  | Answer accuracy | not hand-scored yet | not hand-scored yet |

  - **The plain LLM cites nearby sections, not the right ones.** It often lands in the right part but the wrong section: 259.5 instead of 259.4 for tarmac delays, 382.3/382.5/382.7 (definitions and general rules) for disability questions, and 260.5 for the 24-hour cancellation rule, which is in 259.5.
  - **It uses old or wrong amounts.** A03: 400% of the fare up to $1,350 (the rule says $2,150). A11: a $3,800 baggage limit, a superseded figure; the current rule (254.4) says $4,700. It cites 254.9 for it, which doesn't exist. This is the case for sending the rule text: amounts change with inflation adjustments, and the model's memory lags.
  - **Some answers are right without the right citation.** A08 describes the 24-hour rule correctly but cites the refund rule; A14 says "no" to the doctor's note without citing 382.23. Hand scores will show how much of the gap is in the answers themselves and how much is only in the citations.
  - The assistant also misses A11, but for a different reason: it never finds 254.4, so it doesn't give a limit at all.
  - These are development-set numbers. The reported comparison will be the baseline and the assistant on the held-out set.
- **Targets restated as shares** of the questions run (requirements section 8), before the held-out run. The runner now works out each target count from the number of questions; the development targets are unchanged.
- **The first held-out start was stopped on purpose after 5 questions** (H01-H05, all answered). The assistant and the baseline together need about 208K tokens, more than one day's limit, and the runner couldn't yet stop and continue a run. Nothing from it was saved, and its answers weren't looked at; the official run starts again from H01.
- **Runs can now be stopped and resumed** (`--resume`, see the test plan). Rows are written as each question is answered; a resumed run keeps its name and date-time and counts as one run only if the code, the model and the questions didn't change in between. The assistant's answer code wasn't touched.
- **Final official run: the frozen assistant on the 40 held-out questions** (`results/heldout_run_keyword_20261213-2331`, keyword search with question rewriting, code at commit 0c9ebad, run once, start to finish, not resumed). These are the numbers to report. Answer accuracy still needs hand scores.

  | Measure | Result | Target | Met? |
  |---|---|---|---|
  | Search hit rate | 27 of 32 (84%) | 26 (80%) | yes |
  | Citation accuracy | 23 of 32 (72%) | 28 (87%) | **no** |
  | Correct declines | 8 of 8 (100%) | 8 | yes |
  | Wrong declines | 1 of 32 (3%) | at most 2 | yes |
  | Next steps | 16 of 16 | all | yes |
  | Reading level (median grade) | 8.5 | 8 or lower | **no** |
  | Answer accuracy | not hand-scored yet | 24 (73%) | |

  - **Citation accuracy fell well short of the development run** (13 of 15 there, 23 of 32 here). The nine misses are of three kinds:
    - **Search misses (5): H03, H21, H26, H28, H31.** The right section never reached the model, the same failure as A11 and A14 on the development set. Four are Part 382 (disability), whose 76 sections share much of their wording, and H03 (a travel voucher offered instead of bumping compensation) went to refund sections instead.
    - **"Not found" although a needed section was retrieved (2): H13, H24.** H13 (downgrade from business to economy) had the refund rule 260.6 and its definitions but answered "not found". H24 (a charge for wheelchair help) had 382.91 but not the no-charge rule 382.31.
    - **Answered from a nearby section (1): H29** (what counts as a service animal) cited 382.72 and 382.75 instead of the definition in 382.3, which was retrieved.
  - **The one wrong decline shows over-tuning to the development set.** H18 (bag fee back after a London-Boston bag arrived 20 hours late) was declined as international baggage. The rule does cover it: 260.5 sets a 15-hour limit for international flights of 12 hours or less. The international-baggage decline wording was tightened during development to stop D03 (a lost bag's liability on a New York-Tokyo trip) from being answered with the bag-fee rule; on new questions it also blocks the bag-fee refund it was written against.
  - **Reading level drifted up** from 7.3 on the development set to 8.5.
  - The search hit rate held (84%), and every decline question was declined.
  - Tokens: 165,578 for the 40 questions (about 4,100 a question).
- **Plain-LLM baseline on the held-out set** (`results/heldout_baseline_20261214-0039`, the 32 answer questions, run once, start to finish, the next day on a fresh daily limit). Beside the assistant's held-out run:

  | Measure | Plain LLM | Assistant |
  |---|---|---|
  | Citation accuracy | 6 of 32 (19%) | 23 of 32 (72%) |
  | Made-up citations (section doesn't exist) | 4 answers | none possible: citations are checked against the passages sent |
  | Reading level (median grade) | 7.2 | 8.5 |
  | Answer accuracy | not hand-scored yet | not hand-scored yet |

  - **Question by question:** both cite an expected section on 5 questions, only the assistant on 18, only the plain LLM on 1 (H03, the travel-voucher question, where the assistant's search missed).
  - **Made-up sections:** 250.13 (H02), 254.13 (H12, H18) and 254.9 (H19); none exists.
  - **The plain LLM answered every question**, including H18 (the bag-fee refund the assistant wrongly declined). It has no scope rules, so it never declines or says "not found".
  - **It reads more easily** (grade 7.2 against 8.5). The assistant includes more conditions from the rule text, which lengthens sentences.
  - Whether the assistant's answers are also more often *right*, not just better cited, depends on the hand scores of both sheets.
  - Tokens: 44,276 for the 32 questions.
- **Open:** hand-score both held-out sheets, then fill in the findings memo.
- **Search comparison on the held-out set** (`results/heldout_search_compare_20261214-1231.csv`, search only, no LLM calls, each question searched as written without rewriting). Run after the final assistant run, so it couldn't influence anything.

  | Setup | Development (15) | Held-out (32) |
  |---|---|---|
  | Keyword | 10 | 26 (81%) |
  | Embedding | 11 | 28 (88%) |
  | Hybrid | 11 | 27 (84%) |
  | Reranked | 12 | 27 (84%) |

  - **No setup is clearly better.** The spread is 2 questions out of 32, within chance, and the order changed between the two sets (reranked led on development, embedding on held-out).
  - **The setups miss different questions.** Embedding found H03, H07, H31 and H32 that keyword missed; keyword found H09 and H29 that embedding missed. Reranking lost H02, which every other setup found.
  - **H21 and H26 (disability) were missed by every setup**, so a different search method alone won't fix them.
  - The frozen assistant (keyword plus question rewriting) found 27 of 32, as many as hybrid or reranked, with no extra models.
  - Answer scores for the other setups weren't run; with no clear search winner, they wouldn't change the conclusion.

## Stage 8: Findings memo

- **Draft written** ([findings_memo.md](findings_memo.md)) from the held-out runs only; development scores aren't in it. Answer accuracy is left blank (__) until both held-out sheets are hand-scored, and so is the "Met?" cell for it.
- **Checked before writing:**
  - Speed: the assistant's median was 2.6 seconds a question (longest 4.1), within NFR-4's 15 seconds.
  - Cost: about 3,500 input and 600 output tokens a question. Groq's pages list two prices for this model ($0.15/$0.60 and $0.33/$0.71 per million tokens); at the higher one, a question costs about 0.16 cents, within NFR-3's 5 cents. The runs used the free tier.
  - Out-of-date amounts: five held-out baseline answers (H02, H03, H05, H06, H07) gave superseded limits, such as $1,350 and $1,550 for bumping and $3,800 for bags. The assistant's held-out answers used the current ones ($1,075 in H02, $4,700 in H07).
- **Recommendation in the draft: not ready to try with real travelers.** Two targets were already missed (citation accuracy, reading level) before answer accuracy is known. If hand scores reach the 24-of-32 target, the recommendation stays the same, because of those two misses.
- **Hand scores in** (both held-out sheets, scored by the project owner, not blind):

  | | Fully correct | Partly correct | Wrong |
  |---|---|---|---|
  | Assistant | 9 of 32 (28%) | 17 | 6 |
  | Plain LLM | 0 of 32 | 20 | 12 |

  - **Answer accuracy misses its target badly** (9 against 24). Most misses are `partly`: a condition left out or misstated (for example H17, card refund given but not the traveler's agreement to take miles).
  - **A fixed-wording bug:** the standard next steps give airlines 60 days to answer a complaint; for disability complaints under Part 382 it is 30 (H25, H26).
  - The 6 `wrong` answers: four "not found" replies (H03, H13, H24, H28), the H18 wrong decline, and H31, which denied the time limit the 30-minute rule sets. H21, H26 and H29 missed the expected citation but scored `partly`.
  - The plain LLM was never fully correct; its common faults were invented conditions (a 30-seat test, 30-day deadlines) and out-of-date amounts.
- **Memo filled in.** The bottom line now leads with answer accuracy; failure types and the "before trying it with travelers" list were reordered to match the hand scores.

## Stage 9: Demo page

- **Built `app.py`** (Streamlit): a question box, four example questions, and the frozen assistant's reply shown as `answer.render()` gives it. Kept plain on purpose.
  - Every page shows the "general information, not legal advice" line (NFR-2), a request not to enter personal details (NFR-1), and the tested accuracy (9 of 32 fully correct), so nobody takes a demo answer as checked.
  - Questions aren't logged or stored.
  - The search setup is the tested one (keyword with question rewriting); `src/answer.py` and the search code weren't changed.
- **Key loading:** the key is read from the environment, then `.env`, then Streamlit secrets. This is done in `app.py`, so the frozen answer code needed no change.
- **Daily limit:** about 4,100 tokens a question means roughly 45 questions a day on Groq's free tier, shared by all viewers. A rate-limit error shows "the demo has reached its daily limit, try again tomorrow" instead of a traceback; a missing or rejected key and other service errors also get plain messages.
- **Problem: dollar amounts.** Streamlit reads text between two `$` signs as a math formula, so "$1,075 ... $2,150" would render as garbled math. The page escapes `$` before showing the reply. It also puts each line of the reply in its own paragraph, since Markdown otherwise runs single lines together.
- **`data/processed/chunks.jsonl` is now committed** (404 KB of public federal rule text), since a hosted copy can't run the download and prepare steps. The other generated files stay ignored.
- **Checks:** 8 offline tests in `tests/test_app.py` (Streamlit's AppTest, with the assistant replaced by a stand-in): disclaimer and accuracy note shown, answer and sources shown with `$` kept, example buttons, empty question not sent, daily-limit and missing-key messages, key read from Streamlit secrets. One real question was asked on a local run (the bumping example): it answered 400% of the fare up to $2,150, cited 250.5 and 250.9, and showed the next steps, with no server errors.
- **Section links added.** On the demo page, every section number in a reply (the answer, the sources and the next steps) links to that section on eCFR, the official online edition, at `https://www.ecfr.gov/current/title-14/section-<number>`, opening in a new tab. Only numbers in the five parts covered are linked, and not ones inside a larger number such as a dollar amount. Run on all 32 held-out answers, every linked number was a real section. The links are added by the page, so `answer.render()` and the command-line output are unchanged.
  - **Problem:** eCFR blocks automated requests, and the address format couldn't be opened from the build environment. A local run confirmed the page builds the right addresses; that eCFR serves them is to be confirmed by clicking one.
- **Requirements split for hosting.** `requirements.txt` now lists only what the page imports (streamlit, groq, rank-bm25, snowballstemmer, textstat), since Streamlit Community Cloud installs that file. `requirements-dev.txt` adds pytest, openpyxl and fastembed for local work. fastembed pulls in a large model runtime the page never uses, and was the package most likely to fail to install on the host's Python version. Checked by installing only `requirements.txt` into a fresh environment: none of the dropped packages came in, and the page and search tests passed there.
- **Deploying couldn't be done from the build environment:** the browser there can't open share.streamlit.io, and the API key has to be entered by the owner anyway.
- **Deployed** by the owner on Streamlit Community Cloud at https://flyer-rights.streamlit.app/, from `main` with `app.py` as the main file and the API key in the app's secrets.
