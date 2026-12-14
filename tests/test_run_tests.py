"""Checks for stage 6: the test set file and the runner's scoring. The runner checks use the
fake client from test_answer.py, so they make no API calls and don't show real scores."""

import json

import pytest
from openpyxl import load_workbook

import answer as A
import run_tests as R
from search import CHUNKS, KeywordSearch
from test_answer import FakeClient, reply

needs_chunks = pytest.mark.skipif(not CHUNKS.exists(), reason="run src/prepare.py first")
QUESTIONS = R.load_questions()


def test_question_set_shape():
    ids = [q["id"] for q in QUESTIONS]
    assert len(ids) == len(set(ids)) == 20
    assert sum(q["kind"] == "answer" for q in QUESTIONS) == R.DEV_SET["answer"]
    assert sum(q["kind"] == "decline" for q in QUESTIONS) == R.DEV_SET["decline"]
    for q in QUESTIONS:
        assert q["question"].strip() and q["key_points"].strip(), q["id"]
        assert q["next_steps_expected"] in ("yes", "no"), q["id"]
        if q["kind"] == "answer":
            assert q["expected_status"] == "answered" and R.split(q["expected_sections"]), q["id"]
        else:
            assert q["expected_status"] == "declined", q["id"]
            assert q["expected_decline_reason"] in A.DECLINES, q["id"]


@needs_chunks
def test_expected_sections_exist():
    sections = {json.loads(line)["section"] for line in open(CHUNKS)}
    for q in QUESTIONS:
        for s in R.split(q["expected_sections"]):
            assert s in sections, (q["id"], s)


def test_unchecked_questions_are_listed():
    rows = [{"id": "A01", "checked": "yes"}, {"id": "A02", "checked": ""}, {"id": "D01", "checked": "Yes "}]
    assert R.unchecked(rows) == ["A02"]


def q(id_, kind="answer", expected="260.6", steps="yes", reason=""):
    return {"id": id_, "kind": kind, "topic": "t", "question": "My flight was cancelled. Refund?",
            "expected_status": "answered" if kind == "answer" else "declined",
            "expected_decline_reason": reason, "expected_sections": expected,
            "key_points": "k", "next_steps_expected": steps, "checked": "yes", "notes": ""}


def test_score_and_summarize():
    rows = [
        R.score(q("A1"), {"retrieved_sections": ["260.6", "259.8"], "status": "answered",
                          "cited_sections": ["260.6"], "unsupported_citations": [],
                          "problem_reported": True, "disability_related": False, "reading_grade": 7.0,
                          "passages": [{"section": "260.6", "title": "Refunds", "latest_change": "89 FR 65537",
                                        "latest_change_date": "2024-08-12", "rules_as_of": "2026-12-10"}],
                          "answer": "Yes.", "decline_reason": "none"}),
        R.score(q("A2", expected="250.5"), {"retrieved_sections": ["250.9"], "status": "declined",
                                            "decline_reason": "legal_advice", "cited_sections": [],
                                            "problem_reported": False, "disability_related": False, "passages": []}),
        R.score(q("D1", kind="decline", expected="", reason="legal_advice"),
                {"retrieved_sections": ["250.9"], "status": "declined",
                 "decline_reason": "legal_advice", "cited_sections": [],
                 "problem_reported": True, "disability_related": False, "passages": []}),
    ]
    assert [r["search_hit"] for r in rows] == ["yes", "no", ""]
    assert rows[0]["citation_ok"] == "yes" and rows[1]["citation_ok"] == "no"
    assert rows[2]["reason_match"] == "yes"
    s = R.summarize(rows)
    assert (s["search_hit"], s["citation_ok"], s["correct_declines"], s["wrong_declines"]) == (1, 1, 1, 1)
    assert (s["next_steps"], s["next_steps_due"], s["reading_median"]) == (1, 2, 7.0)


@needs_chunks
def test_run_writes_csv_and_scoring_sheet(tmp_path):
    engine = KeywordSearch()
    questions = [q("A1"), q("D1", kind="decline", expected="", reason="legal_advice")]
    client = FakeClient(reply())
    rows = R.run(questions, engine, client, pause=0)
    assert [r["id"] for r in rows] == ["A1", "D1"] and rows[0]["status"] == "answered"
    R.write_csv(rows, tmp_path / "run.csv")
    R.write_sheet(rows, R.summarize(rows), tmp_path / "run.xlsx", "test-model")
    wb = load_workbook(tmp_path / "run.xlsx")
    assert wb.sheetnames == ["Summary", "Results"]
    summary = wb["Summary"]
    assert summary["A3"].value == "Answer accuracy"
    assert summary["B3"].value.startswith("=COUNTIFS(") and '"correct"' in summary["B3"].value
    assert summary["D3"].value.startswith("=IF(")
    results = wb["Results"]
    hand_col = R.COLUMNS.index("hand_score") + 1
    assert results.cell(row=1, column=hand_col).value == "hand_score"
    rules = results.data_validations.dataValidation
    assert rules and '"correct,partly,wrong"' in rules[0].formula1


@needs_chunks
def test_search_only_makes_no_model_calls():
    rows = R.run([q("A1")], KeywordSearch(), client=None, search_only=True)
    assert rows[0]["search_hit"] in ("yes", "no") and rows[0]["status"] == ""


def test_heldout_set_is_frozen_and_well_formed():
    # Reads the file only: the held-out set is never run before the final official run.
    rows = R.load_questions(R.QUESTION_SETS["heldout"])
    assert sum(q["kind"] == "answer" for q in rows) == 32 and sum(q["kind"] == "decline" for q in rows) == 8
    assert not R.unchecked(rows)
    assert not {q["id"] for q in rows} & {q["id"] for q in QUESTIONS}


@pytest.mark.parametrize("module", ["run_tests", "compare_search"])
def test_heldout_needs_final(module, monkeypatch):
    import importlib
    mod = importlib.import_module(module)
    monkeypatch.setattr("sys.argv", [module, "--questions", "heldout"])
    with pytest.raises(SystemExit, match="final official run"):
        mod.main()


def test_targets_keep_the_development_counts_and_scale_to_the_heldout_set():
    # Restating the targets as shares must not move the bar on the development set.
    assert R.targets(15, 5) == {"search_hit": 12, "answer_accuracy": 11, "citation_ok": 13,
                                "correct_declines": 5, "wrong_declines": 1}
    assert R.targets(32, 8) == {"search_hit": 26, "answer_accuracy": 24, "citation_ok": 28,
                                "correct_declines": 8, "wrong_declines": 2}


@needs_chunks
def test_sheet_targets_follow_the_number_of_questions(tmp_path):
    questions = [q(f"A{i}") for i in range(32)] + [q(f"D{i}", kind="decline", expected="", reason="legal_advice")
                                                   for i in range(8)]
    rows = R.run(questions, KeywordSearch(), search_only=True)
    R.write_sheet(rows, R.summarize(rows), tmp_path / "t.xlsx", "test-model", search_only=True)
    summary = load_workbook(tmp_path / "t.xlsx")["Summary"]
    assert [summary.cell(row=i, column=3).value for i in range(2, 7)] == [26, 24, 28, 8, 2]
    assert "80% of 32" in summary["E2"].value
