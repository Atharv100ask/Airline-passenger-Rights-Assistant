"""Checks for stage 5 answers. They use a fake API client, so they run without an API key
and cost nothing. They check the code around the model (passages, request, citation check,
fixed wording, log), not the quality of the model's answers: that is the stage 6 test set.
"""

import csv
import json
from types import SimpleNamespace

import pytest

import answer as A
from search import CHUNKS, KeywordSearch

needs_chunks = pytest.mark.skipif(not CHUNKS.exists(), reason="run src/prepare.py first")


class FakeClient:
    """Stands in for groq.Groq(): records the request and returns a set reply."""

    def __init__(self, reply=None, finish_reason="stop", model="openai/gpt-oss-120b"):
        self.reply, self.finish_reason, self.model, self.sent = reply, finish_reason, model, None
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.sent = kwargs
        content = None if self.reply is None else json.dumps(self.reply)
        message = SimpleNamespace(content=content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason=self.finish_reason)],
                               model=self.model,
                               usage=SimpleNamespace(prompt_tokens=30000, completion_tokens=4000))


def reply(status="answered", answer="Yes. You get a refund (14 CFR 260.6).", cited=("260.6",),
          reason="none", problem=True, disability=False):
    return {"status": status, "decline_reason": reason, "answer": answer,
            "cited_sections": list(cited), "problem_reported": problem,
            "disability_related": disability}


@pytest.fixture(scope="module")
def engine():
    return KeywordSearch()


QUESTION = "My flight was cancelled. Do I get my money back?"


@needs_chunks
def test_passages_add_each_parts_applicability_section_once(engine):
    passages = A.gather_passages(QUESTION, engine)
    results = [p for p in passages if p["kind"] == "search result"]
    added = [p for p in passages if p["kind"] != "search result"]
    assert len(results) == 5
    parts = {p["part"] for p in results}
    assert {p["section"] for p in added} <= {A.APPLICABILITY[part] for part in parts}
    assert len({p["id"] for p in passages}) == len(passages)  # no passage sent twice


@needs_chunks
def test_request_uses_strict_schema(engine):
    client = FakeClient(reply())
    A.answer(QUESTION, engine=engine, client=client)
    sent = client.sent
    assert sent["model"] == A.MODEL
    fmt = sent["response_format"]
    assert fmt["type"] == "json_schema" and fmt["json_schema"]["strict"] is True
    assert fmt["json_schema"]["schema"] == A.SCHEMA
    assert sent["messages"][0] == {"role": "system", "content": A.SYSTEM}
    assert "<question>\n" + QUESTION in sent["messages"][1]["content"]


@needs_chunks
def test_answer_lists_sources_next_steps_and_disclaimer(engine):
    result = A.answer(QUESTION, engine=engine, client=FakeClient(reply()))
    assert result["cited_sections"] == ["260.6"] and result["unsupported_citations"] == []
    text = A.render(result)
    assert "- 14 CFR 260.6 Refunding fare" in text and "latest change 89 FR 65537" in text
    assert "Rules current as of 2026-12-10" in text
    assert A.NEXT_STEPS in text and A.NEXT_STEPS_DISABILITY not in text
    assert text.endswith(A.DISCLAIMER)


@needs_chunks
def test_citation_not_among_passages_is_flagged(engine):
    bad = reply(answer="Yes (14 CFR 260.6). See also 14 CFR 399.88.", cited=("260.6",))
    result = A.answer(QUESTION, engine=engine, client=FakeClient(bad))
    assert result["cited_sections"] == ["260.6", "399.88"]
    assert result["unsupported_citations"] == ["399.88"]
    assert "Warning: the answer cites sections it wasn't given: 14 CFR 399.88" in A.render(result)


@needs_chunks
@pytest.mark.parametrize("reason", list(A.DECLINES))
def test_declines_use_fixed_wording(engine, reason):
    r = reply(status="declined", answer="", cited=(), reason=reason, problem=False)
    result = A.answer("Should I sue the airline?", engine=engine, client=FakeClient(r))
    text = A.render(result)
    assert text.startswith(A.DECLINES[reason])
    assert "Sources:" not in text and A.NEXT_STEPS not in text


@needs_chunks
def test_not_found_and_disability_next_steps(engine):
    r = reply(status="not_found", answer="", cited=(), problem=True, disability=True)
    text = A.render(A.answer("My wheelchair was damaged.", engine=engine, client=FakeClient(r)))
    assert text.startswith(A.NOT_FOUND)
    assert A.NEXT_STEPS in text and A.NEXT_STEPS_DISABILITY in text


@needs_chunks
def test_cut_off_reply_becomes_an_error_reply(engine):
    result = A.answer(QUESTION, engine=engine, client=FakeClient(None, finish_reason="length"))
    assert result["status"] == "error"
    assert "stop reason: length" in A.render(result)


def test_check_citations_normalizes_prefixes():
    r = reply(answer="See 14 CFR § 250.5.", cited=("14 CFR 250.5", "250.9"))
    cited, unsupported = A.check_citations(r, [{"section": "250.5"}])
    assert cited == ["250.5", "250.9"] and unsupported == ["250.9"]


def test_reading_grade_ignores_citations():
    plain = "You get your money back. The airline must pay it fast."
    assert A.reading_grade(plain + " (14 CFR 260.6)") == A.reading_grade(plain)


@needs_chunks
def test_log_writes_one_row_that_opens_in_excel(engine, tmp_path):
    path = tmp_path / "answers.csv"
    for qid in ("Q01", "Q02"):
        A.log(A.answer(QUESTION, engine=engine, client=FakeClient(reply()), question_id=qid), path)
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf") and raw.count(b"\xef\xbb\xbf") == 1  # one BOM, at the start
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    assert [r["question_id"] for r in rows] == ["Q01", "Q02"]
    assert rows[0]["cited_sections"] == "260.6" and rows[0]["est_cost_usd"] == "0.0069"
    assert len(rows[0]["retrieved_sections"].split("; ")) == 5


def test_load_env_reads_key_without_overriding(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("# comment\nANSWER_TEST_KEY='abc'\nEMPTY_ONE=\n")
    monkeypatch.delenv("ANSWER_TEST_KEY", raising=False)
    A.load_env(env)
    import os
    assert os.environ["ANSWER_TEST_KEY"] == "abc" and "EMPTY_ONE" not in os.environ
    monkeypatch.setenv("ANSWER_TEST_KEY", "set-already")
    A.load_env(env)
    assert os.environ["ANSWER_TEST_KEY"] == "set-already"


def test_citations_with_paragraphs_or_bare_section_signs_are_caught():
    # Seen in a development run: the model listed "260.5(e)" and wrote "§ 382.75(a)" inline.
    r = reply(answer="Use the forms in § 382.75(a) and §§ 382.79.", cited=("260.5(e)", "14 CFR § 260.5(b)"))
    cited, unsupported = A.check_citations(r, [{"section": "260.5"}])
    assert cited == ["260.5", "382.75", "382.79"]
    assert unsupported == ["382.75", "382.79"]


def test_reading_grade_ignores_bare_section_citations():
    plain = "You get your money back. The airline must pay it fast."
    assert A.reading_grade(plain + " See § 382.75(a).") == A.reading_grade(plain + " See.")
