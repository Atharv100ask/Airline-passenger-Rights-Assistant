# Findings: Airline Passenger Rights Assistant

**Date:** December 2026 · **Status:** draft; answer accuracy (marked __) still being scored by hand

## Bottom line

The assistant points travelers to the right federal rule far more often than an AI chatbot answering from memory: 72% of the time, against 19%. It is **not ready to try with real travelers yet.** It missed two of its targets, the right rule for disability questions is often not found, and __ of 32 answers were fully correct (target 24).

## What was tested

The assistant answers travelers' questions using five parts of the federal airline rules: bumping, lost and delayed bags, tarmac delays, refunds, and disability access. Each answer names the rule section it relies on, so a traveler can check it. Before testing, 40 new questions were set aside that were never used while building it: 32 it should answer and 8 it should decline, such as questions about another country's rules. The targets were set before any testing. This was the only run on these questions, and nothing was changed after seeing the results.

## Results against targets

| Measure | What it means | Result | Target | Met? |
|---|---|---|---|---|
| Answer accuracy | Answers a reviewer marked fully correct | __ of 32 (__%) | 24 (73%) | __ |
| Finds the rule | The right rule section was among the 5 shown to the AI | 27 of 32 (84%) | 26 (80%) | Yes |
| Cites the rule | The answer names the right rule section | 23 of 32 (72%) | 28 (87%) | **No** |
| Declines correctly | Out-of-scope questions it declined | 8 of 8 | 8 of 8 | Yes |
| Declines wrongly | Fair questions it refused | 1 of 32 | 2 or fewer | Yes |
| Complaint steps | Answers about something going wrong that say how to complain | 16 of 16 | All | Yes |
| Reading level | Median US school grade needed to read the answers | 8.5 | 8 or lower | **No** |

## Compared with asking an AI directly

The same AI model, given the same instructions but no rule text, cited the right section on 6 of 32 questions (19%). Four answers cited sections that don't exist. Five used out-of-date dollar limits, such as $3,800 for a lost bag where the current rule says $4,700. It was fully correct on __ of 32, against __ for the assistant. It reads a little more easily (grade 7.2), likely because it includes fewer of the rules' conditions.

## What goes wrong

- **The right rule isn't found (5 questions).** Four are disability questions. The disability rules have 76 sections with similar wording. *Example:* asked whether an airline can allow only two wheelchair users per flight, it answered from the wheelchair-storage rules instead of the rule on limiting numbers.
- **It has the rule but says "not found" (2).** *Example:* a traveler moved from business to economy asked for a refund. The refund rule was in front of it, but it said the rules don't cover this.
- **It cites a nearby rule instead (1).** *Example:* for an emotional-support cat, it cited the service-animal rules instead of the definition that settles the question.
- **It refuses a fair question (1).** A bag-fee refund for a late bag on a London–Boston flight was declined as an international lost-bag claim. The wording that caused this was added during building to fix a different question. It is the kind of mistake that testing on new questions is meant to catch.

## Speed and cost

Answers took a median of 2.6 seconds; none took more than 15. Each question used about 4,100 AI tokens, which costs under 0.2 cents at the AI provider's listed prices. The targets were under 15 seconds and under 5 cents.

## Before trying it with travelers

1. Improve how disability rules are found, then test again on a fresh set of new questions.
2. Narrow the international lost-bag decline so it no longer blocks bag-fee refunds.
3. Shorten sentences to reach grade 8.

**Limits of this test:** 32 questions is a small sample, and one person wrote the questions and scored the answers.
