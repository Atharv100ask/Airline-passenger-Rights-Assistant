# User stories

Each story lists its acceptance criteria and the requirements it covers (see [requirements.md](requirements.md)). The same stories are in `jira/user_stories.csv` for import into Jira.

## Version 1

### US-1: Ask a passenger-rights question in plain English

As a traveler with a disrupted trip, I want to ask what I'm owed in plain English, so that I don't have to read the federal rules myself.

**Covers:** FR-1, FR-2 · **Priority:** High

**Acceptance criteria**

- Given the rules are loaded, when I type a question such as "My flight was cancelled. Do I get my money back?", then I get a short answer in plain English.
- Given I ask a question, when the answer is shown, then it is based only on passages retrieved from the loaded rules.

### US-2: Cite the rule behind every answer

As a consumer advocate, I want every answer to cite the section it came from, so that I can quote the rule in a complaint.

**Covers:** FR-3 · **Priority:** High

**Acceptance criteria**

- Given the assistant answers a question, then the answer cites at least one section, such as 14 CFR 260.6.
- Given an answer cites a section, then that section appears in the passages the answer was based on.

### US-3: Say "not found" instead of guessing

As a traveler, I want the assistant to tell me when the rules don't answer my question, so that I don't argue with the airline over something I'm not owed.

**Covers:** FR-4 · **Priority:** High

**Acceptance criteria**

- Given the retrieved passages don't contain the answer, when I ask the question, then the assistant says it couldn't find the answer in the loaded rules.
- Given that case, then the answer makes no claim about my rights and gives no citation.

### US-4: Decline questions about one airline's own policy

As a traveler, I want questions about a specific airline's policy declined with a pointer to that airline's documents, so that I don't mistake a federal minimum for what my airline offers.

**Covers:** FR-5 · **Priority:** High

**Acceptance criteria**

- Given I ask "Does Delta give meal vouchers for a 2-hour delay?", then the assistant says federal rules set a minimum and to check the airline's customer-service plan or contract of carriage.
- Given such a question, then the assistant doesn't state what the airline offers.

### US-5: Decline other countries' rules and international baggage claims

As a traveler, I want questions about other countries' rules or international baggage claims declined with the reason, so that I know to look elsewhere.

**Covers:** FR-5 · **Priority:** Medium

**Acceptance criteria**

- Given I ask about EU delay compensation, then the assistant says it covers U.S. federal rules only.
- Given I ask how much I can claim for a bag lost on an international trip, then the assistant says those claims are mostly governed by an international treaty that it doesn't cover.

### US-6: Decline legal advice

As a traveler, I want legal-advice questions declined, so that the tool never acts as my lawyer.

**Covers:** FR-5, NFR-2 · **Priority:** Medium

**Acceptance criteria**

- Given I ask "Should I sue the airline?" or "Will I win my complaint?", then the assistant says it can't give legal advice or predict the outcome.
- Given any answer, then the page shows that the assistant gives general information, not legal advice.

### US-7: Say when a rule covers only some flights

As a traveler, I want to know when a rule might not apply to my flight, so that I don't expect something the airline doesn't owe me.

**Covers:** FR-11 · **Priority:** Medium

**Acceptance criteria**

- Given I ask about being bumped, when the rule applies only to some flights (for example, aircraft with 30 or more seats), then the answer says so.
- Given I ask about a foreign airline's flight, then the answer says whether the rule covers flights that start or end in the U.S.

### US-8: Tell me what to do next when something went wrong

As a traveler with a disrupted trip, I want to know where to complain, so that I can act on the answer.

**Covers:** FR-9 · **Priority:** High

**Acceptance criteria**

- Given my question is about something that went wrong, then the answer ends with next steps: contact the airline first, then file a complaint with DOT.
- Given my question is about disability assistance, then the next steps also mention asking for the airline's Complaints Resolution Official.

### US-9: Answer in plain language

As a traveler, I want answers I can understand without legal training, so that I can use them at the airport.

**Covers:** FR-10 · **Priority:** Medium

**Acceptance criteria**

- Given the 15 answer questions in the test set, then the median Flesch-Kincaid grade of the answers, with citations removed, is 8 or lower.
- Given an answer uses a legal term such as "involuntary denied boarding", then it explains the term.

### US-10: Show the source passages and the rules date

As a consumer advocate, I want to see the passages an answer was based on and how current they are, so that I can read the exact wording and know it hasn't changed.

**Covers:** FR-6, FR-7 · **Priority:** Medium

**Acceptance criteria**

- Given an answer is shown, when I open the sources, then I see each passage with its section number and title.
- Given an answer is shown, then I see the date the rules were current as of, and the Federal Register citation of each cited section's latest change.

### US-11: Log every question for scoring

As a business analyst, I want every question logged with the retrieved sections and the answer, so that test runs can be scored in Excel.

**Covers:** FR-8, NFR-1 · **Priority:** High

**Acceptance criteria**

- Given I run the test set, then each question produces one row with the question ID, retrieved section numbers, answer and cited sections.
- Given the log, then it opens in Excel without manual cleanup.
- Given the log, then it contains no personal data.

### US-12: Score the assistant against a hand-checked test set

As a business analyst, I want a hand-checked test set with target scores, so that we know whether the assistant is good enough before anyone relies on it.

**Covers:** Section 8 · **Priority:** High

**Acceptance criteria**

- Given the test set has 15 answer questions and 5 decline questions, each checked by hand against the rules and DOT's consumer pages, when I run it, then I can report every measure in requirements section 8.
- Given the results, then each measure is compared with its target, which was set before the first run.

## Later

### US-13: Compare search setups, including reranking

As a business analyst, I want four search setups compared on the same test set, so that the choice between them is based on evidence.

**Covers:** Section 8 · **Priority:** Medium

**Acceptance criteria**

- Given the four setups (keyword; embedding; hybrid, which merges the two ranked lists with reciprocal rank fusion; and reranked, where a reranking model re-scores hybrid's top 20 and keeps the best 5) run on the same questions, then I can report search hit rate, then answer scores, for each.
- Given the results, then I can list which questions each setup got right that the others missed.
- Given the same 15 answer questions run through a plain LLM with no search, then its answer accuracy is reported beside all four setups' scores.

### US-14: Write a findings memo for non-technical readers

As a non-technical manager, I want a one-page summary of what the assistant gets right and wrong, so that I can decide whether it's ready to try with real travelers.

**Covers:** Section 8 · **Priority:** Medium

**Acceptance criteria**

- Given the test results, then the memo fits on one page, states each score against its target, and lists the main failure types with an example of each.
- Given the memo, then it uses no technical terms without explaining them.
