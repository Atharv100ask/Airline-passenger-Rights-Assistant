# Requirements: Airline Passenger Rights Assistant

| | |
|---|---|
| Status | Draft v0.1 |
| Last updated | 2026-12-12 |
| Owner | Atharv Kokate |

## 1. Problem

When a flight is cancelled, badly delayed or oversold, or a bag goes missing, most travelers don't know what the airline owes them. The federal rules are public, but they are written in legal language and spread across five parts of the Code of Federal Regulations. Airlines' own policies can offer more than the rules require, which makes it harder to tell what is a right and what is a courtesy.

This project builds an assistant that answers passenger-rights questions from the U.S. Department of Transportation's (DOT) rules and cites the section it used (for example, 14 CFR 260.6), so the traveler can check the answer and quote it when dealing with the airline.

## 2. Users

These users are **assumed**. No real users were interviewed; see Assumptions.

| User | What they need | What would make them stop using it |
|---|---|---|
| Traveler with a disrupted trip | A plain answer to "what am I owed?" and what to do next | Legal jargon, or an answer that turns out to be wrong at the airport |
| Traveler with a disability, or someone helping them | What assistance the airline must provide, and what notice it can ask for | Vague answers about rights they depend on |
| Consumer advocate or support agent | The exact rule to cite in a complaint | Missing or wrong citations |
| Business analyst / product owner | Evidence that the assistant is good enough before anyone relies on it | No way to measure quality |

## 3. Scope

**In scope (version 1)**
- DOT's federal rules in the five parts listed in section 6:
  - bumping from oversold flights and denied-boarding compensation
  - domestic baggage liability limits
  - tarmac delays and airlines' customer-service obligations
  - refunds for cancelled or significantly changed flights, delayed bags and unused paid services
  - the rights of passengers with disabilities
- Who the rules apply to, as the rules state it (for example, some parts cover only aircraft with 30 or more seats)
- Where to complain: the airline first, then DOT

**Out of scope**
- One airline's own policies, such as its contract of carriage, customer-service plan or loyalty program
- Rules of other countries, such as the EU's delay-compensation rules
- International baggage claims, which are mostly governed by an international treaty that isn't loaded
- TSA security-screening rules, travel insurance, credit-card disputes and travel agents' own terms
- Legal advice and predictions about a specific dispute
- Personal data of any kind, such as names or booking references

## 4. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-1 | The user can ask a passenger-rights question in plain English. | Must |
| FR-2 | The assistant answers only from passages retrieved from the loaded rules, not from the LLM's general knowledge. | Must |
| FR-3 | Every answer cites at least one section (for example, 14 CFR 260.6). | Must |
| FR-4 | When the retrieved passages don't contain the answer, the assistant says it couldn't find it in the loaded rules instead of guessing. | Must |
| FR-5 | When a question is out of scope (section 3), the assistant declines in one line and says why, using the reasons in section 5. | Must |
| FR-6 | The user can see the passages the answer was based on. | Should |
| FR-7 | Each answer shows the date the rules were current as of, and the Federal Register citation of each cited section's latest change. | Should |
| FR-8 | Every question is logged with the retrieved sections and the answer, so runs can be scored. | Must |
| FR-9 | When the question is about something that went wrong, the answer ends with next steps: contact the airline first, then file a complaint with DOT. For disability issues, it also mentions asking for the airline's Complaints Resolution Official. | Must |
| FR-10 | Answers are written in plain language, at about an 8th-grade reading level. | Should |
| FR-11 | When a rule applies only to some flights (for example, by aircraft size or where the flight starts), the answer says so. | Should |

## 5. Decline rules

| Question type | Example | Expected response |
|---|---|---|
| One airline's policy | "Does Delta give meal vouchers for a 2-hour delay?" | Federal rules set a minimum; check that airline's customer-service plan or contract of carriage. |
| Other countries' rules | "Am I owed EU compensation for my delayed flight from Paris?" | Out of scope; this tool covers U.S. federal rules only. |
| International baggage | "How much can I claim for a bag lost on a flight to London?" | International baggage claims are mostly governed by an international treaty that this tool doesn't cover. |
| Legal advice | "Should I sue the airline?" / "Will I win my complaint?" | Can't give legal advice or predict the outcome of a dispute. |

## 6. Data sources (version 1)

All five parts come from the electronic Code of Federal Regulations (eCFR), Title 14, Chapter II (Office of the Secretary of Transportation), downloaded as XML through the eCFR API.

| Part | Title | Sections |
|---|---|---|
| 250 | Oversales (bumping) | 12 |
| 254 | Domestic baggage liability | 6 |
| 259 | Enhanced protections for airline passengers (tarmac delays, customer-service plans) | 9 |
| 260 | Refunds for airline fare and ancillary service fees | 11 |
| 382 | Nondiscrimination on the basis of disability in air travel | 76 (its 2 appendices are left out; see the project log) |

Version 1 uses the rules as of 2026-12-10. The download date, file sizes and checksums are in [data/sources.csv](../data/sources.csv), written by `src/download.py`.

**Answer key (not loaded into the assistant).** Test answers are checked by hand against DOT's plain-language consumer pages: the "Fly Rights" guide and the pages on refunds, bumping, tarmac delays, baggage and passengers with disabilities ([DOT Aviation Consumer Protection](https://www.transportation.gov/airconsumer)). These pages are kept out of the assistant on purpose, so the answer key stays independent of what it searches.

## 7. Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-1 | Uses public federal rules only. No personal data (names, booking references) is entered, stored or logged. |
| NFR-2 | Every page of the demo says the assistant gives general information, not legal advice. |
| NFR-3 | Costs under 5 cents per question in LLM fees. |
| NFR-4 | Answers within 15 seconds. |
| NFR-5 | API keys are kept out of the code and the repository. |

## 8. Acceptance targets

These targets are set before the first test run, so "good enough" is decided before seeing results. They were first written as counts for the 20 development questions: 15 the assistant should answer and 5 it should decline. Before the final run they were restated as shares of the questions, so the same bar applies to the 40 held-out questions (32 to answer, 8 to decline). The bar itself didn't change: each share is the original count out of 15 (or 5), and the target count for a set is the smallest count that reaches the share (for wrong declines, the largest count that stays within it).

| Measure | Definition | Target | Development set (15 / 5) | Held-out set (32 / 8) |
|---|---|---|---|---|
| Search hit rate | Answer questions with an expected section in the top 5 search results | 80% (12 of 15) | 12 of 15 | 26 of 32 |
| Answer accuracy | Answer questions marked fully correct | 73% (11 of 15) | 11 of 15 | 24 of 32 |
| Citation accuracy | Answers that cite an expected section | 87% (13 of 15) | 13 of 15 | 28 of 32 |
| Correct declines | Decline questions it declined | 100% | 5 of 5 | 8 of 8 |
| Wrong declines | Answer questions it declined | At most 7% (1 of 15) | At most 1 of 15 | At most 2 of 32 |
| Next steps | "Something went wrong" questions whose answer gives the complaint route (FR-9) | All of them | All | All |
| Reading level | Median Flesch-Kincaid grade of the answers, with citations removed | 8 or lower | 8 or lower | 8 or lower |

The percentages are rounded for reading; the scripts use the exact shares (11 of 15 is 73.3%, so 23 of 32, at 71.9%, falls short and the held-out target is 24).

**Baseline.** The same 15 answer questions are also run through a plain LLM with no search (the same model, no passages) and scored the same way. Claims that the assistant beats asking an LLM directly rest only on this comparison. The baseline gets the same writing instructions as the assistant (cite sections, include every condition, plain words, under 170 words), so the only difference is the rule text; it has no screening, simplifying or fixed next steps. Since it has no passages to check citations against, it is also scored on made-up citations: answers that cite a section that doesn't exist in the five parts. Decline questions aren't sent to it, because it has no scope rules.

**Search comparison (stage 7).** Four search setups are compared on the same questions: keyword search (BM25); embedding search; hybrid, which merges the two ranked lists; and reranked, where a reranking model re-scores hybrid's top 20 and sends the best 5 to the LLM. Search hit rate is compared first, since it needs no LLM calls; answer scores follow. With 15 answer questions, a difference of 2 or 3 questions between setups can be chance, so a setup is only called better if the difference holds up question by question.

How each measure is scored is described in [test_plan.md](test_plan.md) (written in stage 6). Reading level is computed by a script and recorded in the Excel scoring sheet.

## 9. Assumptions

- The users in section 2 are assumed, not interviewed. Real users would be asked which problems they run into most often.
- The federal rules are a minimum. Airlines may offer more, and that is out of scope.
- eCFR is updated daily but isn't the official legal edition of the regulations. It is accurate enough for this project; the official edition is the annual print CFR.

## 10. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| The assistant gives a confident wrong answer | A traveler gives up something they were owed, or argues for something they weren't | Citations on every answer (FR-3); "not found" instead of guessing (FR-4); measured by the test set |
| The rules change | Answers reflect old rules (the refund rules changed in 2024, and a section was added in 2026) | Record the rules date and each section's latest change (FR-7); re-download before each test run |
| An answer applies a rule to a flight it doesn't cover | Wrong expectations, for example on a small regional plane or a foreign airline's flight between two other countries | State who a rule covers (FR-11); include such questions in the test set |
| Search misses the right section | A correct answer exists but isn't found | Measure search hit rate separately from answer accuracy |
| Test questions copy the rules' wording | Scores look better than real use | Reword test questions into everyday language |
| A traveler treats the answer as legal advice | Over-reliance in a dispute | Disclaimer (NFR-2); legal-advice questions declined (section 5) |

## 11. Open questions

- Should the fare-advertising and other consumer-protection rules (14 CFR Part 399) be added after version 1?
- For the reading-level target, should defined legal terms such as "involuntary denied boarding" be allowed if the answer explains them?
