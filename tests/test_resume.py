"""Checks for stopping and resuming a test run. They use a fake API client and the plain-LLM
baseline mode (one model call per question, no search), so they make no API calls."""

import csv
import json
from types import SimpleNamespace

import pytest

import answer as A
import run_tests as R
from search import CHUNKS

needs_chunks = pytest.mark.skipif(not CHUNKS.exists(), reason="run src/prepare.py first")
DEV_ANSWER_IDS = [q["id"] for q in R.load_questions() if q["kind"] == "answer"]


class CountingClient:
    """Fake groq.Groq(): counts calls, returns a baseline reply, and can be told to raise
    KeyboardInterrupt on a given call to act like Ctrl-C."""

    def __init__(self, interrupt_on=None):
        self.calls, self.interrupt_on = 0, interrupt_on
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls += 1
        if self.calls == self.interrupt_on:
            raise KeyboardInterrupt
        content = json.dumps({"answer": "Yes (14 CFR 260.6).", "cited_sections": ["260.6"]})
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content),
                                                        finish_reason="stop")],
                               model="openai/gpt-oss-120b",
                               usage=SimpleNamespace(prompt_tokens=500, completion_tokens=800))


@pytest.fixture
def offline(tmp_path, monkeypatch):
    """Run main() against tmp_path with a fake client; returns a function that runs it."""
    monkeypatch.setattr(R, "RESULTS", tmp_path)
    monkeypatch.setattr(A, "load_env", lambda *a, **k: None)
    state = {}

    def go(argv, client):
        state["client"] = client
        monkeypatch.setattr(R.groq, "Groq", lambda **k: client)
        monkeypatch.setattr("sys.argv", ["run_tests", *argv])
        R.main()

    return go


def ids_in(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [r["id"] for r in csv.DictReader(f)]


@needs_chunks
def test_rows_are_written_as_they_are_answered_and_ctrl_c_keeps_them(offline, tmp_path, capsys):
    with pytest.raises(SystemExit):
        offline(["--baseline", "--pause", "0"], CountingClient(interrupt_on=4))
    [path] = tmp_path.glob("dev_baseline_*.csv")
    assert ids_in(path) == DEV_ANSWER_IDS[:3]
    assert not list(tmp_path.glob("*.xlsx"))  # no scoring sheet for an unfinished run
    out = capsys.readouterr().out
    assert "Stopped after 3 of 15" in out
    assert R.resume_command(path, ["--baseline", "--pause", "0"]) in out
    assert "--pause 0 --resume" in out


@needs_chunks
def test_resume_answers_only_what_is_left_and_retries_errors(offline, tmp_path):
    with pytest.raises(SystemExit):
        offline(["--baseline", "--pause", "0"], CountingClient(interrupt_on=5))
    [path] = tmp_path.glob("dev_baseline_*.csv")
    rows = R.load_rows(path)
    rows[1]["status"] = "error"  # as if the second question had failed
    R.write_csv(rows, path)

    client = CountingClient()
    offline(["--baseline", "--pause", "0", "--resume", str(path)], client)
    assert client.calls == 15 - 3  # 4 rows kept, minus the error, so 12 asked
    assert ids_in(path) == DEV_ANSWER_IDS  # one row per question, in question order
    assert "error" not in {r["status"] for r in R.load_rows(path)}
    assert (tmp_path / f"{path.stem}.xlsx").exists()  # same run name and stamp


@needs_chunks
@pytest.mark.parametrize("argv", [[], ["--setup", "hybrid"], ["--questions", "heldout", "--final"]])
def test_resume_refuses_a_file_from_different_options(offline, tmp_path, argv):
    path = tmp_path / "dev_baseline_20261214-1000.csv"
    R.write_csv([], path)
    with pytest.raises(SystemExit, match="doesn't match these options|can't be combined"):
        offline([*argv, "--resume", str(path)], CountingClient())


def test_resume_refuses_questions_from_another_set(offline, tmp_path):
    path = tmp_path / "dev_baseline_20261214-1000.csv"
    R.write_csv([{c: "" for c in R.COLUMNS} | {"id": "H01", "status": "answered"}], path)
    with pytest.raises(SystemExit, match="aren't in this question set: H01"):
        offline(["--baseline", "--resume", str(path)], CountingClient())


def test_resume_command_keeps_the_options_and_replaces_an_old_resume():
    path = R.ROOT / "results" / "heldout_run_keyword_20261214-1000.csv"
    argv = ["--questions", "heldout", "--final", "--pause", "40", "--resume", "old.csv"]
    assert R.resume_command(path, argv) == (
        ".venv/bin/python src/run_tests.py --questions heldout --final --pause 40 "
        "--resume results/heldout_run_keyword_20261214-1000.csv")


def test_finished_rows_leave_out_errors_and_blanks():
    rows = [{"id": "A1", "status": "answered"}, {"id": "A2", "status": "error"},
            {"id": "A3", "status": ""}, {"id": "A4", "status": "declined"}]
    assert [r["id"] for r in R.finished(rows)] == ["A1", "A4"]
