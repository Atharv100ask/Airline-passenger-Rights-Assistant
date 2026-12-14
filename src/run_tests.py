"""Stage 6: run the test set and score it against the acceptance targets.

How it works:
  1. Read eval/questions.csv. Refuse to run unless every question is marked checked = yes,
     so results are never produced from questions nobody has checked.
  2. Answer each question with src/answer.py, pausing between questions to stay under
     Groq's free-tier rate limit. When the limit is hit anyway, the Groq client waits the
     time the server asks for and retries; if it still fails, the runner waits a minute
     and tries again, then stops and keeps what it has.
  3. Score each question by script: search hit, status, citations, next steps, reading
     level. Answer accuracy is left for a person to score in the sheet.
  4. Write each question's row to results/<run name>.csv as soon as it's scored, so a run
     that stops early (Ctrl-C, or a rate limit that isn't lifted) keeps what it has and can
     be resumed with --resume. When every question has a row, write a scoring sheet,
     results/<run name>.xlsx, with a Summary tab that compares every measure with its target.

Run:  .venv/bin/python src/run_tests.py                 the full test (about 10 minutes)
      .venv/bin/python src/run_tests.py --search-only   search hit rate only, no model calls
      .venv/bin/python src/run_tests.py --setup hybrid  use another search setup (stage 7)
      .venv/bin/python src/run_tests.py --baseline      plain-LLM baseline: same model, no rule
                                                        text, answer questions only (stage 7)
      .venv/bin/python src/run_tests.py --questions heldout --final   the final official run
      .venv/bin/python src/run_tests.py --trial         run even if questions are unchecked;
                                                        results are marked as a trial
      add --resume results/<run name>.csv (with the options the run started with) to continue
      a run that stopped early; questions that ended in an error are tried again
"""

import argparse
import csv
import datetime
import math
import re
import shlex
import statistics
import sys
import time
from fractions import Fraction
from pathlib import Path

import groq
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.worksheet.datavalidation import DataValidation

import answer as A
import baseline as B
from retrieval import SETUPS, make_engine

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "eval" / "questions.csv"
# dev: the 20 development questions, for runs while building. heldout: the 40 held-out
# questions, kept for the final official run only (needs --final).
QUESTION_SETS = {"dev": QUESTIONS, "heldout": ROOT / "eval" / "heldout_questions.csv"}
RESULTS = ROOT / "results"
PAUSE = 25          # seconds between questions: about 2 a minute fits 8,000 tokens a minute
RETRY_WAIT = 60     # seconds to wait after the client's own retries give up
DEV_SET = {"answer": 15, "decline": 5}
# Acceptance targets as shares of the questions run (requirements section 8). They are the
# original 20-question targets as exact fractions, so the development set gets back exactly
# 12, 11, 13, 5 and at most 1, and the held-out set (32 / 8) gets 26, 24, 28, 8 and at most 2.
AT_LEAST = {"search_hit": Fraction(12, 15), "answer_accuracy": Fraction(11, 15),
            "citation_ok": Fraction(13, 15), "correct_declines": Fraction(1)}
AT_MOST = {"wrong_declines": Fraction(1, 15)}

COLUMNS = ["id", "kind", "topic", "question", "expected_status", "expected_decline_reason",
           "expected_sections", "key_points", "search_query", "retrieved_sections", "search_hit", "status",
           "decline_reason", "reason_match", "answer", "cited_sections", "citation_ok",
           "unsupported_citations", "next_steps_expected", "next_steps_shown", "reading_grade", "simplified",
           "hand_score", "hand_notes", "input_tokens", "output_tokens", "seconds"]


def split(cell):
    return [s.strip() for s in cell.split(";") if s.strip()]


def load_questions(path=QUESTIONS):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def unchecked(questions):
    return [q["id"] for q in questions if q["checked"].strip().lower() != "yes"]


def score(q, result):
    """One results row: the question, what the assistant did, and the script's scores."""
    expected = set(split(q["expected_sections"]))
    retrieved = result.get("retrieved_sections", [])
    cited = result.get("cited_sections", [])
    status = result.get("status", "")
    yes = lambda b: "yes" if b else "no"
    return {
        **{k: q[k] for k in ("id", "kind", "topic", "question", "expected_status",
                             "expected_decline_reason", "expected_sections", "key_points",
                             "next_steps_expected")},
        "search_query": result.get("search_query", ""),
        "retrieved_sections": "; ".join(retrieved),
        "search_hit": yes(expected & set(retrieved)) if expected else "",
        "status": status,
        "decline_reason": result.get("decline_reason", ""),
        "reason_match": (yes(result.get("decline_reason") == q["expected_decline_reason"])
                         if q["kind"] == "decline" and status == "declined" else ""),
        "answer": result.get("rendered") or (A.render(result) if status else ""),
        "cited_sections": "; ".join(cited),
        "citation_ok": yes(expected & set(cited)) if q["kind"] == "answer" and status else "",
        "unsupported_citations": "; ".join(result.get("unsupported_citations", [])),
        "next_steps_shown": yes(result.get("problem_reported")) if status else "",
        "reading_grade": result.get("reading_grade", ""),
        "simplified": ("yes" if result.get("simplified") else "no") if status == "answered" else "",
        "hand_score": "", "hand_notes": "",
        "input_tokens": result.get("input_tokens", ""),
        "output_tokens": result.get("output_tokens", ""),
        "seconds": result.get("seconds", ""),
    }


def summarize(rows):
    """The script-scored measures, as counts. Answer accuracy needs hand scores."""
    ans = [r for r in rows if r["kind"] == "answer"]
    dec = [r for r in rows if r["kind"] == "decline"]
    grades = [float(r["reading_grade"]) for r in ans
              if r["status"] == "answered" and r["reading_grade"] != ""]
    steps = [r for r in ans if r["next_steps_expected"] == "yes"]
    return {
        "search_hit": sum(r["search_hit"] == "yes" for r in ans),
        "citation_ok": sum(r["citation_ok"] == "yes" for r in ans),
        "correct_declines": sum(r["status"] == "declined" for r in dec),
        "wrong_declines": sum(r["status"] == "declined" for r in ans),
        "next_steps": sum(r["next_steps_shown"] == "yes" for r in steps),
        "next_steps_due": len(steps),
        "reading_median": round(statistics.median(grades), 1) if grades else None,
        "answers": len(ans), "declines": len(dec),
    }


def targets(answers, declines):
    """Target counts for a run with this many answer and decline questions."""
    t = {k: math.ceil(share * (declines if k == "correct_declines" else answers))
         for k, share in AT_LEAST.items()}
    t.update({k: math.floor(share * answers) for k, share in AT_MOST.items()})
    return t


def pct(share):
    return f"{float(share):.0%}"


def write_csv(rows, path):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)


def write_sheet(rows, summary, path, model, search_only=False, trial=False, setup="keyword",
                question_set="dev", rewrite=True, baseline=False):
    """Results tab (one row per question, with a hand_score dropdown) and a Summary tab whose
    formulas count from the Results tab, so the summary updates as hand scores are entered."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Results"
    ws.append(COLUMNS)
    for r in rows:
        ws.append([r[c] for c in COLUMNS])
    for cell in ws[1]:
        cell.font = Font(bold=True)
    ws.freeze_panes = "E2"
    col = {name: ws.cell(row=1, column=i + 1).column_letter for i, name in enumerate(COLUMNS)}
    widths = {"question": 45, "key_points": 60, "answer": 70, "topic": 22}
    for name, letter in col.items():
        ws.column_dimensions[letter].width = widths.get(name, 14)
        if name in widths:
            for cell in ws[letter][1:]:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
    last = len(rows) + 1
    dv = DataValidation(type="list", formula1='"correct,partly,wrong"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"{col['hand_score']}2:{col['hand_score']}{last}")

    s = wb.create_sheet("Summary")
    rng = lambda name: f"Results!${col[name]}$2:${col[name]}${last}"
    kind = rng("kind")
    s.append(["Measure", "Result", "Target", "Met?", "How it's scored"])
    t, na, nd = targets(summary["answers"], summary["declines"]), summary["answers"], summary["declines"]
    of = lambda k, n: f"; target {pct((AT_LEAST | AT_MOST)[k])} of {n}"
    lines = [
        ("Search hit rate", f'=COUNTIFS({kind},"answer",{rng("search_hit")},"yes")', t["search_hit"], ">=",
         "an expected section in the top 5 search results" + of("search_hit", na)),
        ("Answer accuracy", f'=COUNTIFS({kind},"answer",{rng("hand_score")},"correct")', t["answer_accuracy"], ">=",
         "hand_score = correct (fill in the Results tab)" + of("answer_accuracy", na)),
        ("Citation accuracy", f'=COUNTIFS({kind},"answer",{rng("citation_ok")},"yes")', t["citation_ok"], ">=",
         "cites at least one expected section" + of("citation_ok", na)),
        ("Correct declines", f'=COUNTIFS({kind},"decline",{rng("status")},"declined")', t["correct_declines"], ">=",
         "decline questions that were declined" + of("correct_declines", nd)),
        ("Wrong declines", f'=COUNTIFS({kind},"answer",{rng("status")},"declined")', t["wrong_declines"], "<=",
         "answer questions that were declined; at most " + pct(AT_MOST["wrong_declines"]) + f" of {na}"),
        ("Next steps", f'=COUNTIFS({kind},"answer",{rng("next_steps_expected")},"yes",'
                       f'{rng("next_steps_shown")},"yes")',
         f'=COUNTIFS({kind},"answer",{rng("next_steps_expected")},"yes")', ">=",
         "complaint route shown where expected"),
        ("Reading level (median grade)", summary["reading_median"], 8, "<=",
         "Flesch-Kincaid grade of the answers, computed by the script"),
    ]
    if baseline:  # no search or declines; the targets are the assistant's, shown for comparison
        lines = [lines[1], lines[2],
                 ("Made-up citations", f'=COUNTIFS({kind},"answer",{rng("unsupported_citations")},"?*")',
                  None, None, "answers citing a section that doesn't exist in the five parts"),
                 lines[6]]
    for i, (name, result, target, op, how) in enumerate(lines, start=2):
        met = f'=IF(B{i}="","",IF(B{i}{op}C{i},"yes","no"))' if op else ""
        s.append([name, result, target, met, how])
    s.append([])
    s.append(["Model", model if not search_only else "none (search only)"])
    s.append(["Run", path.stem])
    s.append(["Search setup", "none (plain-LLM baseline: no rule text sent)" if baseline else setup])
    s.append(["Question set", question_set])
    if baseline:
        s.append(["Targets", "the assistant's targets, shown for comparison; the baseline isn't held to them"])
    else:
        s.append(["Question rewriting", "off" if not rewrite or search_only else "on"])
    if trial:
        s.append(["TRIAL", "Some questions weren't checked by hand; these results don't count."])
    s.append(["Questions", f"{summary['answers']} answer, {summary['declines']} decline"])
    for cell in s[1]:
        cell.font = Font(bold=True)
    for letter, width in zip("ABCDE", (28, 10, 10, 8, 55)):
        s.column_dimensions[letter].width = width
    wb.move_sheet("Summary", offset=-1)
    wb.active = 0
    wb.save(path)


NUMERIC = ("reading_grade", "input_tokens", "output_tokens", "seconds")
STAMP = re.compile(r"\d{8}-\d{4}")


def append_row(row, path):
    """Add one scored row to the run's CSV right away, so a stopped run keeps it."""
    new = not path.exists() or path.stat().st_size == 0
    with open(path, "a", newline="", encoding="utf-8-sig" if new else "utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        if new:
            w.writeheader()
        w.writerow(row)
        f.flush()


def load_rows(path):
    """Rows from a run's CSV, with numbers turned back into numbers."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in NUMERIC:
            if r.get(k, "") != "":
                r[k] = float(r[k]) if "." in r[k] else int(r[k])
    return rows


def finished(rows):
    """Rows that count as done on resume. Errors (and rows with no status) are tried again."""
    return [r for r in rows if r["status"] not in ("", "error")]


def run_name(question_set, setup, stamp, baseline=False, search_only=False, no_rewrite=False,
             trial=False):
    name = (f"{question_set}_search_{setup}_{stamp}" if search_only
            else f"{question_set}_baseline_{stamp}" if baseline
            else f"{question_set}_run_{setup}{'_norewrite' if no_rewrite else ''}_{stamp}")
    return f"trial_{name}" if trial else name


def resume_command(csv_path, argv=None):
    """The command that continues this run: the same options, plus --resume <csv>."""
    argv = list(sys.argv[1:] if argv is None else argv)
    kept, skip = [], False
    for a in argv:
        if skip:
            skip = False
        elif a == "--resume":
            skip = True
        elif not a.startswith("--resume="):
            kept.append(a)
    path = Path(csv_path).resolve()
    shown = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
    return ".venv/bin/python src/run_tests.py " + shlex.join(kept + ["--resume", str(shown)])


def answer_with_retries(q, engine, client, rewrite=True, baseline=False):
    for attempt in range(3):
        try:
            if baseline:
                return B.answer(q["question"], client=client, question_id=q["id"])
            return A.answer(q["question"], engine=engine, client=client, question_id=q["id"],
                            rewrite=rewrite)
        except groq.RateLimitError:
            if attempt == 2:
                raise
            print(f"  rate limit still hit; waiting {RETRY_WAIT}s", flush=True)
            time.sleep(RETRY_WAIT)


def run(questions, engine, client=None, search_only=False, pause=PAUSE, rewrite=True,
        baseline=False, csv_path=None):
    """Answer and score the questions in order. With csv_path, each row is appended to that
    file as soon as it's scored. Stops early, keeping the rows so far, on Ctrl-C or when the
    rate limit isn't lifted; the caller sees which questions have no row."""
    rows = []
    for i, q in enumerate(questions):
        try:
            if search_only:
                results = engine.search(q["question"], A.K)
                result = {"retrieved_sections": [r["section"] for r in results]}
            else:
                if i:
                    time.sleep(pause)
                print(f"{q['id']} ...", end=" ", flush=True)
                try:
                    result = answer_with_retries(q, engine, client, rewrite, baseline)
                except groq.RateLimitError:
                    print("\nThe rate limit wasn't lifted (the daily limit may be used up). "
                          "Stopping; the questions answered so far are kept.")
                    break
                except groq.APIError as e:  # one question failing shouldn't lose the whole run
                    result = {"status": "error", "stop_reason": f"API error: {e.__class__.__name__}",
                              "retrieved_sections": [], "cited_sections": [], "passages": [],
                              "problem_reported": False, "disability_related": False}
                print(result["status"], flush=True)
        except KeyboardInterrupt:
            print("\nStopped (Ctrl-C); the questions answered so far are kept.")
            break
        row = score(q, result)
        rows.append(row)
        if csv_path:
            append_row(row, csv_path)
    return rows


def main():
    parser = argparse.ArgumentParser(description="Run and score the test set.")
    parser.add_argument("--questions", choices=list(QUESTION_SETS), default="dev",
                        help="dev (default): the 20 development questions; heldout: the final test set")
    parser.add_argument("--final", action="store_true",
                        help="required with --questions heldout: confirms this is the final official run")
    parser.add_argument("--trial", action="store_true",
                        help="run even if some questions are unchecked; results are named and marked as a trial")
    parser.add_argument("--setup", choices=SETUPS, default="keyword",
                        help="search setup to use (default keyword)")
    parser.add_argument("--no-rewrite", action="store_true",
                        help="search with the questions as asked, without rewriting them first")
    parser.add_argument("--baseline", action="store_true",
                        help="plain-LLM baseline: the same model with no search or rule text, "
                             "answer questions only")
    parser.add_argument("--search-only", action="store_true",
                        help="score search hit rate only, without calling the model")
    parser.add_argument("--resume", metavar="CSV",
                        help="continue a run that stopped early, from its results CSV; give the "
                             "same options the run started with")
    parser.add_argument("--pause", type=float, default=PAUSE,
                        help=f"seconds between questions (default {PAUSE})")
    args = parser.parse_args()

    if args.questions == "heldout" and not args.final:
        sys.exit("The held-out questions are kept for the final official run. "
                 "Add --final only when everything is built (see docs/test_plan.md).")
    if args.baseline and (args.search_only or args.no_rewrite or args.setup != "keyword"):
        sys.exit("--baseline uses no search, so it can't be combined with --setup, "
                 "--no-rewrite or --search-only.")
    questions = load_questions(QUESTION_SETS[args.questions])
    missing = unchecked(questions)
    if missing and args.trial:
        print(f"TRIAL RUN: {len(missing)} questions aren't checked yet. These results don't count "
              "toward the acceptance targets; re-run after checking.\n")
    elif missing:
        sys.exit(f"{len(missing)} questions aren't marked checked = yes in {QUESTIONS.name}: "
                 f"{', '.join(missing)}. Check them by hand first (docs/test_plan.md).")

    if args.baseline:
        questions = [q for q in questions if q["kind"] == "answer"]
    trial = bool(args.trial and missing)
    name_for = lambda stamp: run_name(args.questions, args.setup, stamp, args.baseline,
                                      args.search_only, args.no_rewrite, trial)
    done = []
    if args.resume:
        csv_path = Path(args.resume).resolve()
        if args.search_only:
            sys.exit("--search-only runs are free and quick; start a new one instead of resuming.")
        if not csv_path.exists():
            sys.exit(f"No such file: {args.resume}")
        stamp = csv_path.stem.rsplit("_", 1)[-1]
        if not STAMP.fullmatch(stamp) or csv_path.stem != name_for(stamp):
            sys.exit(f"{csv_path.name} doesn't match these options: they would continue "
                     f"{name_for(stamp if STAMP.fullmatch(stamp) else '<stamp>')}.csv. "
                     "Give the options the run started with (question set, --setup, "
                     "--baseline, --no-rewrite, --trial).")
        ids = {q["id"] for q in questions}
        old = load_rows(csv_path)
        if unknown := [r["id"] for r in old if r["id"] not in ids]:
            sys.exit(f"{csv_path.name} has questions that aren't in this question set: "
                     f"{', '.join(unknown)}.")
        done = finished(old)
        write_csv(done, csv_path)  # drop error rows; they're tried again below
        print(f"Resuming {csv_path.name}: {len(done)} of {len(questions)} questions done, "
              f"{len(questions) - len(done)} to go.\n")
    else:
        RESULTS.mkdir(exist_ok=True)
        csv_path = RESULTS / f"{name_for(datetime.datetime.now().strftime('%Y%m%d-%H%M'))}.csv"
    out_dir, name = csv_path.parent, csv_path.stem
    done_ids = {r["id"] for r in done}
    pending = [q for q in questions if q["id"] not in done_ids]
    engine = None if args.baseline else make_engine(args.setup)
    client = None
    if not args.search_only:
        A.load_env()
        client = groq.Groq(max_retries=5)  # waits the server's retry-after time on a 429
    rows = run(pending, engine, client, args.search_only, args.pause, rewrite=not args.no_rewrite,
               baseline=args.baseline, csv_path=csv_path)

    by_id = {r["id"]: r for r in done + rows}
    rows = [by_id[q["id"]] for q in questions if q["id"] in by_id]  # in question order
    write_csv(rows, csv_path)
    shown = f"{out_dir.relative_to(ROOT) if out_dir.is_relative_to(ROOT) else out_dir}/{name}"
    if len(rows) < len(questions):
        print(f"\nStopped after {len(rows)} of {len(questions)} questions. The rows so far are in "
              f"{shown}.csv; the scoring sheet is written once every question has a row.")
        print(f"To continue this run:\n  {resume_command(csv_path)}")
        sys.exit(1)
    summary = summarize(rows)
    write_sheet(rows, summary, out_dir / f"{name}.xlsx", A.MODEL, args.search_only,
                trial=trial, setup=args.setup, question_set=args.questions,
                rewrite=not args.no_rewrite, baseline=args.baseline)

    t = targets(summary["answers"], summary["declines"])
    if args.baseline:
        made_up = sum(bool(r["unsupported_citations"]) for r in rows)
        print(f"\nPLAIN-LLM BASELINE (no rule text sent), {summary['answers']} answer questions")
        print(f"Citation accuracy: {summary['citation_ok']} of {summary['answers']} (assistant's target {t['citation_ok']})")
        print(f"Made-up citations: {made_up} answers cite a section that doesn't exist")
        print(f"Reading level:     median grade {summary['reading_median']}")
        print("Answer accuracy:   score it by hand in the sheet's hand_score column")
        print(f"Saved {shown}.csv and {shown}.xlsx")
        report_errors(rows, csv_path)
        return
    print(f"\nSearch hit rate:   {summary['search_hit']} of {summary['answers']} (target {t['search_hit']})")
    if not args.search_only:
        print(f"Citation accuracy: {summary['citation_ok']} of {summary['answers']} (target {t['citation_ok']})")
        print(f"Correct declines:  {summary['correct_declines']} of {summary['declines']} (target {t['correct_declines']})")
        print(f"Wrong declines:    {summary['wrong_declines']} of {summary['answers']} (target at most {t['wrong_declines']})")
        print(f"Next steps:        {summary['next_steps']} of {summary['next_steps_due']} (target all)")
        print(f"Reading level:     median grade {summary['reading_median']} (target 8 or lower)")
        print(f"Answer accuracy:   score it by hand in the sheet's hand_score column (target {t['answer_accuracy']})")
    print(f"Saved {shown}.csv and {shown}.xlsx")
    report_errors(rows, csv_path)


def report_errors(rows, csv_path):
    errors = [r["id"] for r in rows if r["status"] == "error"]
    if errors:
        print(f"\n{len(errors)} questions ended in an error ({', '.join(errors)}). "
              f"To try them again in this run:\n  {resume_command(csv_path)}")


if __name__ == "__main__":
    main()
