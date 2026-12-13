"""Checks for stage 4 keyword search.

The smoke checks at the bottom use questions worded like the rules. They only show that
search works at all; they are not the test set and say nothing about quality.
They need data/processed/chunks.jsonl, so run src/download.py and src/prepare.py first.
"""

import pytest

from search import CHUNKS, KeywordSearch, tokenize

needs_chunks = pytest.mark.skipif(not CHUNKS.exists(), reason="run src/prepare.py first")


def test_tokenize_lowercases_drops_stopwords_and_stems():
    assert tokenize("Do I get Refunds for cancelled flights?") == ["get", "refund", "cancel", "flight"]


def test_tokenize_empty_question():
    assert tokenize("what is the") == []


@pytest.fixture(scope="module")
def engine():
    return KeywordSearch()


@needs_chunks
def test_results_are_ranked_and_limited(engine):
    results = engine.search("checked bag fee", k=5)
    assert 0 < len(results) <= 5
    scores = [r["score"] for r in results]
    assert scores == sorted(scores, reverse=True)
    assert [r["rank"] for r in results] == list(range(1, len(results) + 1))


@needs_chunks
def test_no_shared_words_returns_nothing(engine):
    assert engine.search("xyzzy plugh") == []


@needs_chunks
@pytest.mark.parametrize("question, expected", [
    ("denied boarding compensation oversold flight", {"250.5", "250.9"}),
    ("lengthy tarmac delay contingency plan", {"259.4"}),
    ("refund for cancelled flight", {"260.6"}),
    ("service animal in the cabin", {"382.72", "382.73", "382.74", "382.77", "382.79"}),
    ("baggage liability limit domestic", {"254.4"}),
    ("wheelchair assistance connecting flight terminal", {"382.91"}),
])
def test_smoke_expected_section_in_top_5(engine, question, expected):
    sections = {r["section"] for r in engine.search(question, k=5)}
    assert sections & expected, f"top 5 was {sections}"
