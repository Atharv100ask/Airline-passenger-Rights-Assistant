"""Checks for stage 7's search setups. Most use stand-ins for the models, so they run fast and
offline; the smoke checks at the bottom need the downloaded models (.cache/fastembed)."""

import numpy as np
import pytest

import retrieval as RV
from search import CHUNKS

CHUNK_LIST = [{"id": f"c{i}", "section": f"1.{i}", "heading_path": f"Part 1 > 1.{i}", "text": f"text {i}"}
              for i in range(4)]
needs_models = pytest.mark.skipif(not (RV.CACHE.exists() and CHUNKS.exists()),
                                  reason="run src/retrieval.py once to download the models")


def test_ranked_orders_by_score_and_numbers_ranks():
    out = RV.ranked(CHUNK_LIST, [0.1, 0.9, 0.5, 0.9], k=3)
    assert [r["id"] for r in out] == ["c1", "c3", "c2"]  # ties keep chunk order
    assert [r["rank"] for r in out] == [1, 2, 3]


def test_hybrid_merges_lists_with_reciprocal_rank_fusion():
    class Keyword:  # ranks c0 first, c2 second; c1 and c3 share no words with the question
        def search(self, question, k):
            return [{"id": "c0", "rank": 1}, {"id": "c2", "rank": 2}]

    class Embedding:  # ranks c2, c3, c1, c0
        def scores(self, question):
            return np.array([0.1, 0.5, 0.9, 0.7])

    h = object.__new__(RV.HybridSearch)
    h.chunks, h.keyword, h.embedding = CHUNK_LIST, Keyword(), Embedding()
    out = h.search("q", k=4)
    # c2: 1/62 + 1/61 beats c0: 1/61 + 1/64, which beats c3 (1/62 only) and c1 (1/63 only)
    assert [r["id"] for r in out] == ["c2", "c0", "c3", "c1"]
    assert out[0]["score"] == round(1 / 62 + 1 / 61, 4)


def test_reranked_reorders_the_hybrid_pool():
    class Hybrid:
        def search(self, question, k):
            return [dict(c) for c in CHUNK_LIST[:k]]

    class Reranker:
        def rerank(self, question, texts):
            return [0.2, 3.0, -1.0, 1.5][:len(texts)]

    r = object.__new__(RV.RerankedSearch)
    r.chunks, r.hybrid, r.reranker, r.candidates = CHUNK_LIST, Hybrid(), Reranker(), 4
    assert [x["id"] for x in r.search("q", k=2)] == ["c1", "c3"]


def test_chunk_vectors_are_cached_until_chunks_change(tmp_path, monkeypatch):
    monkeypatch.setattr(RV, "PROCESSED", tmp_path)
    calls = []

    class Model:
        def passage_embed(self, texts):
            calls.append(len(texts))
            return [np.array([1.0, 1.0]) * (i + 1) for i in range(len(texts))]

    e = object.__new__(RV.EmbeddingSearch)
    e.chunks, e.model = CHUNK_LIST, Model()
    first = e._chunk_vectors("test/model")
    assert np.allclose(np.linalg.norm(first, axis=1), 1.0)  # stored unit-length
    e._chunk_vectors("test/model")
    assert calls == [4]  # second call read the saved file
    e.chunks = CHUNK_LIST[:3]
    e._chunk_vectors("test/model")
    assert calls == [4, 3]  # chunks changed, so vectors were recomputed


def test_unknown_setup_is_rejected():
    with pytest.raises(ValueError, match="unknown search setup"):
        RV.make_engine("magic")


@needs_models
@pytest.mark.parametrize("setup", ["embedding", "hybrid", "reranked"])
def test_smoke_domestic_baggage_limit(setup):
    # Worded like the rules, so it only shows each setup works at all. Not a test-set question.
    results = RV.make_engine(setup).search("carrier liability limit for lost baggage on domestic flights", k=5)
    assert len(results) == 5 and [r["rank"] for r in results] == [1, 2, 3, 4, 5]
    assert "254.4" in {r["section"] for r in results}
