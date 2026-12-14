"""Stage 7: compare the four search setups on the test set's answer questions.

For each setup (keyword, embedding, hybrid, reranked), search every answer question and
check whether an expected section is in the top 5 (search hit rate). No model calls, so
it's free and takes under a minute. Prints the hit rate per setup and a question-by-question
table, so you can see which questions each setup found that the others missed (US-13), and
saves the table to results/search_compare_<date-time>.csv.

Run:  .venv/bin/python src/compare_search.py           (needs every question checked)
      .venv/bin/python src/compare_search.py --trial   before the hand check; marked as a trial
"""

import argparse
import csv
import datetime
import sys

import run_tests as R
from retrieval import SETUPS, make_engine
from search import load_chunks


def compare(questions, setups=SETUPS, chunks=None):
    """{setup: {question id: (hit?, top-5 sections)}} for the answer questions."""
    chunks = chunks if chunks is not None else load_chunks()
    answer_qs = [q for q in questions if q["kind"] == "answer"]
    out = {}
    for setup in setups:
        rows = R.run(answer_qs, make_engine(setup, chunks), search_only=True)
        out[setup] = {r["id"]: (r["search_hit"] == "yes", r["retrieved_sections"]) for r in rows}
    return out


def main():
    parser = argparse.ArgumentParser(description="Compare search setups on the test set.")
    parser.add_argument("--trial", action="store_true", help="run even if questions are unchecked")
    parser.add_argument("--questions", choices=list(R.QUESTION_SETS), default="dev",
                        help="dev (default) or heldout (final official comparison only)")
    parser.add_argument("--final", action="store_true", help="required with --questions heldout")
    args = parser.parse_args()

    if args.questions == "heldout" and not args.final:
        sys.exit("The held-out questions are kept for the final official run; add --final only then.")
    questions = R.load_questions(R.QUESTION_SETS[args.questions])
    missing = R.unchecked(questions)
    if missing and not args.trial:
        sys.exit(f"{len(missing)} questions aren't checked yet; check them first or add --trial.")

    results = compare(questions)
    ids = list(next(iter(results.values())))
    by_id = {q["id"]: q for q in questions}

    print(f"{'question':<10}{'expected':<18}" + "".join(f"{s:<11}" for s in SETUPS))
    for qid in ids:
        marks = "".join(f"{'hit' if results[s][qid][0] else '-':<11}" for s in SETUPS)
        print(f"{qid:<10}{by_id[qid]['expected_sections']:<18}{marks}")
    print(f"{'hit rate':<28}" + "".join(
        f"{sum(h for h, _ in results[s].values())} of {len(ids):<6}" for s in SETUPS))
    if missing:
        print("\nTRIAL: some questions aren't checked by hand yet; these numbers don't count.")

    R.RESULTS.mkdir(exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M")
    path = R.RESULTS / f"{'trial_' if missing else ''}{args.questions}_search_compare_{stamp}.csv"
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["id", "topic", "expected_sections"]
                   + [f"{s}_{c}" for s in SETUPS for c in ("hit", "top5")])
        for qid in ids:
            w.writerow([qid, by_id[qid]["topic"], by_id[qid]["expected_sections"]]
                       + [v for s in SETUPS for v in ("yes" if results[s][qid][0] else "no",
                                                      results[s][qid][1])])
    print(f"Saved {path.relative_to(R.ROOT)}")


if __name__ == "__main__":
    main()
