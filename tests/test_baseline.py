"""Checks for the plain-LLM baseline. They use the fake client from test_answer.py, so they
make no API calls. They check that the baseline gets no rule text and is scored the same way
as the assistant, not how good its answers are: that is what the baseline run measures."""

import pytest
from openpyxl import load_workbook

import baseline as B
import run_tests as R
from search import CHUNKS
from test_answer import FakeClient
from test_run_tests import q

needs_chunks = pytest.mark.skipif(not CHUNKS.exists(), reason="run src/prepare.py first")
SECTIONS = {"260.6", "250.5", "382.75"}


def base_reply(answer="Yes. You get a refund (14 CFR 260.6).", cited=("260.6",)):
    return {"answer": answer, "cited_sections": list(cited)}


def test_request_sends_no_rule_text_and_uses_the_same_model_settings():
    client = FakeClient(base_reply())
    B.answer("My flight was cancelled. Do I get a refund?", client=client, sections=SECTIONS)
    sent = client.sent
    user = sent["messages"][1]["content"]
    assert user == "<question>\nMy flight was cancelled. Do I get a refund?\n</question>"
    assert "<passage" not in user
    assert sent["model"] == B.A.MODEL and sent["max_completion_tokens"] == B.A.MAX_TOKENS
    assert sent["response_format"]["json_schema"]["strict"] is True


def test_made_up_section_is_flagged_and_real_ones_are_not():
    text = "Yes (14 CFR 260.6). You also get meals (14 CFR 259.99)."
    result = B.answer("q", client=FakeClient(base_reply(text, ("260.6",))), sections=SECTIONS)
    assert result["cited_sections"] == ["260.6", "259.99"]
    assert result["unsupported_citations"] == ["259.99"]
    assert "Not in the rules: 14 CFR 259.99" in result["rendered"]


def test_cut_off_reply_becomes_an_error():
    result = B.answer("q", client=FakeClient(None, finish_reason="length"), sections=SECTIONS)
    assert result["status"] == "error" and result["cited_sections"] == []


def test_baseline_is_scored_like_the_assistant():
    result = B.answer("q", client=FakeClient(base_reply()), sections=SECTIONS)
    row = R.score(q("A1"), result)
    assert row["citation_ok"] == "yes" and row["search_hit"] == "no"
    assert row["status"] == "answered" and row["next_steps_shown"] == "no"
    assert row["answer"].startswith("Yes. You get a refund")


@needs_chunks
def test_run_with_baseline_writes_its_own_summary(tmp_path):
    rows = R.run([q("A1")], None, FakeClient(base_reply()), pause=0, baseline=True)
    R.write_sheet(rows, R.summarize(rows), tmp_path / "b.xlsx", "test-model", baseline=True)
    summary = load_workbook(tmp_path / "b.xlsx")["Summary"]
    names = [summary.cell(row=i, column=1).value for i in range(2, 6)]
    assert names == ["Answer accuracy", "Citation accuracy", "Made-up citations",
                     "Reading level (median grade)"]
    assert not summary["D4"].value  # no target for made-up citations
    assert any(c.value and "plain-LLM baseline" in str(c.value) for c in summary["B"])


def test_baseline_cant_be_combined_with_a_search_setup(monkeypatch):
    monkeypatch.setattr("sys.argv", ["run_tests", "--baseline", "--setup", "hybrid"])
    with pytest.raises(SystemExit, match="can't be combined"):
        R.main()
