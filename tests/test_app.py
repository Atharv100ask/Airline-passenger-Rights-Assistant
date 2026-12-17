"""Checks for the demo page (app.py). The assistant is replaced by a stand-in, so they make no
API calls. They check what the page shows, not how good the answers are."""

from pathlib import Path

import groq
import httpx
import pytest
from streamlit.testing.v1 import AppTest

import answer
import search

APP = str(Path(__file__).resolve().parent.parent / "app.py")

RESULT = {
    "status": "answered",
    "answer": "Yes. You get 400% of the one-way fare, up to $2,150 (14 CFR 250.5).",
    "cited_sections": ["250.5"],
    "unsupported_citations": [],
    "passages": [{"section": "250.5", "title": "Amount of denied boarding compensation",
                  "latest_change": "Inflation adjustment", "latest_change_date": "2025-01-01",
                  "rules_as_of": "2026-12-01"}],
    "problem_reported": False,
    "disability_related": False,
}


def rate_limited(*args, **kwargs):
    response = httpx.Response(429, request=httpx.Request("POST", "https://api.groq.com"))
    raise groq.RateLimitError("rate limited", response=response, body=None)


@pytest.fixture
def app(monkeypatch):
    """The page, with a test key, no .env and no real search or API calls."""
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(answer, "load_env", lambda *a, **k: None)
    monkeypatch.setattr(search, "KeywordSearch", lambda *a, **k: object())
    asked = []

    def fake_answer(question, **kwargs):
        asked.append(question)
        return RESULT

    monkeypatch.setattr(answer, "answer", fake_answer)
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.asked = asked
    return at


def shown(at):
    return "\n".join(m.value for m in at.markdown)


def test_page_says_general_information_not_legal_advice(app):
    assert not app.exception
    assert any("not legal advice" in i.value for i in app.info)


def test_answer_shows_sources_with_dollar_amounts_kept(app):
    app.text_area(key="question").input("I was bumped. What am I owed?")
    app.button[-1].click().run()  # the Ask button
    assert app.asked == ["I was bumped. What am I owed?"]
    text = shown(app)
    assert "up to \\$2,150" in text  # escaped so it isn't read as a math formula
    assert ("14 CFR [250.5](https://www.ecfr.gov/current/title-14/section-250.5) "
            "Amount of denied boarding compensation") in text
    assert "not legal advice" in text


def test_example_button_fills_the_box_and_asks(app):
    app.button[0].click().run()
    assert app.text_area(key="question").value == app.asked[0]
    assert "Sources:" in shown(app)


def test_page_states_tested_accuracy(app):
    assert any("9 of 32 answers were fully correct" in w.value for w in app.warning)


def test_empty_question_is_not_sent(app):
    app.button[-1].click().run()
    assert app.asked == []
    assert any("Type a question first" in w.value for w in app.warning)


def test_daily_limit_shows_a_plain_message(app, monkeypatch):
    monkeypatch.setattr(answer, "answer", rate_limited)
    app.text_area(key="question").input("Do I get a refund?")
    app.button[-1].click().run()
    assert not app.exception
    assert "daily limit" in shown(app)


def test_missing_key_shows_a_plain_message(app, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY")
    app.text_area(key="question").input("Do I get a refund?")
    app.button[-1].click().run()
    assert not app.exception
    assert "no API key was found" in shown(app)
    assert app.asked == []


def test_key_is_read_from_streamlit_secrets(app, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY")
    app.secrets["GROQ_API_KEY"] = "secret-key"
    app.text_area(key="question").input("Do I get a refund?")
    app.button[-1].click().run()
    assert app.asked == ["Do I get a refund?"]


def test_section_numbers_link_to_ecfr_and_other_numbers_dont(app, monkeypatch):
    reply = dict(RESULT, answer=("Yes, within 7 days (14 CFR 260.6(a)(2) and 382.103). A fee "
                                 "of $1,250.50 isn't a section, and neither is 89 FR 84818."))
    monkeypatch.setattr(answer, "answer", lambda question, **kwargs: reply)
    app.text_area(key="question").input("Do I get a refund?")
    app.button[-1].click().run()
    text = shown(app)
    assert "[260.6](https://www.ecfr.gov/current/title-14/section-260.6)(a)(2)" in text
    assert "[382.103](https://www.ecfr.gov/current/title-14/section-382.103)" in text
    assert "\\$1,250.50" in text and "section-250.50" not in text
    assert "89 FR 84818" in text and "2025-01-01" in text  # rule-change notes stay as they are
    assert "[259.7](" not in text  # no next steps in this reply

