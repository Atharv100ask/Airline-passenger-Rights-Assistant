# Findings: Airline Passenger Rights Assistant

**Date:** December 2026

## Bottom line

The assistant is **not ready to try with real travelers.** Only 9 of 32 answers were fully correct, far below the target of 24. Most of the others were on the right track but left out a condition that matters. It still does much better than an AI chatbot answering from memory: that chatbot was fully correct on none of the 32, cited the right rule 19% of the time against the assistant's 72%, and often gave out-of-date dollar amounts.

## What was tested

The assistant answers travelers' questions using five parts of the federal airline rules: bumping, lost and delayed bags, tarmac delays, refunds, and disability access. Each answer names the rule section it relies on, so a traveler can check it. Before testing, 40 new questions were set aside that were never used while building it: 32 it should answer and 8 it should decline, such as questions about another country's rules. The targets were set before any testing. This was the only run on these questions, and nothing was changed after seeing the results.

## Results against targets

| Measure | What it means | Result | Target | Met? |
|---|---|---|---|---|
| Answer accuracy | Answers a reviewer marked fully correct | 9 of 32 (28%) | 24 (73%) | **No** |
| Finds the rule | The right rule section was among the 5 shown to the AI | 27 of 32 (84%) | 26 (80%) | Yes |
| Cites the rule | The answer names the right rule section | 23 of 32 (72%) | 28 (87%) | **No** |
| Declines correctly | Out-of-scope questions it declined | 8 of 8 | 8 of 8 | Yes |
| Declines wrongly | Fair questions it refused | 1 of 32 | 2 or fewer | Yes |
| Complaint steps | Answers about something going wrong that say how to complain | 16 of 16 | All | Yes |
| Reading level | Median US school grade needed to read the answers | 8.5 | 8 or lower | **No** |

Each answer was scored as fully correct, partly correct (right direction, but missing a key point or adding a wrong one) or wrong.

| | Fully correct | Partly correct | Wrong |
|---|---|---|---|
| Assistant | 9 | 17 | 6 |
| AI from memory | 0 | 20 | 12 |

## Compared with asking an AI directly

The same AI model, given the same instructions but no rule text, was wrong twice as often (12 answers against 6) and never fully correct. Four answers cited sections that don't exist. Five used out-of-date dollar limits, such as $3,800 for a lost bag where the current rule says $4,700. It also often added conditions that aren't in the rules, such as a deadline of 30 days or a limit to planes with more than 30 seats. It reads a little more easily (grade 7.2), likely because it includes fewer of the rules' conditions.

## What goes wrong

- **A condition is left out or misstated (most of the 17 partly correct answers).** *Example:* on a refund paid in airline miles, it gave the card refund but didn't say the traveler must agree to take miles.
- **Wrong complaint deadline in the standard wording (2).** For disability complaints, the fixed complaint steps say the airline has 60 days to reply. Under the disability rules it is 30.
- **The right rule isn't found, or it says "not found" (5).** Four are disability questions; the disability rules have 76 sections with similar wording. *Example:* asked how many service dogs a traveler can bring, it said the rules don't cover it.
- **It refuses a fair question (1).** A bag-fee refund for a late bag on a London–Boston flight was declined as an international lost-bag claim. The wording that caused this was added during building to fix a different question. It is the kind of mistake that testing on new questions is meant to catch.

## Speed and cost

Answers took a median of 2.6 seconds; none took more than 15. Each question used about 4,100 AI tokens, which costs under 0.2 cents at the AI provider's listed prices. The targets were under 15 seconds and under 5 cents.

## Before trying it with travelers

1. Make answers include every condition in the rule, for example by checking each answer against the rule text before it is shown.
2. Fix the disability complaint deadline, and improve how disability rules are found.
3. Narrow the international lost-bag decline, and shorten sentences to reach grade 8.
4. Test again on a fresh set of new questions.

**Limits of this test:** 32 questions is a small sample, and one person wrote the questions and scored the answers, knowing which answers came from which system.
