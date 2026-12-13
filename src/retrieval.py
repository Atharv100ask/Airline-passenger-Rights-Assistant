"""Stage 7: three more ways to search the chunks, to compare with keyword search (stage 4).

  keyword    BM25 on word stems (src/search.py). Finds chunks that share the question's words.
  embedding  Turns the question and every chunk into vectors with a small embedding model
             (BAAI/bge-small-en-v1.5) and returns the chunks whose vectors point the same way.
             Finds chunks with the same meaning even when the words differ ("doctor's note"
             vs. "medical certificate").
  hybrid     Runs both and merges the two ranked lists with reciprocal rank fusion: each chunk
             scores 1 / (60 + its rank) in each list, and the scores are added. A chunk near
             the top of either list rises; one near the top of both rises most.
  reranked   Takes hybrid's top 20 and lets a reranking model (a cross-encoder,
             Xenova/ms-marco-MiniLM-L-12-v2) read the question and each chunk together and
             score how well the chunk answers it. The best k are kept.

Both models run on this computer: no API calls and no cost. They're downloaded once (about
200 MB) into .cache/fastembed. Chunk vectors are saved in data/processed/ and recomputed
only when the chunks or the model change.

Run:  .venv/bin/python src/retrieval.py "Can the airline ask for a doctor's note?" --setup hybrid
"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from search import KeywordSearch, load_chunks

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache" / "fastembed"
PROCESSED = ROOT / "data" / "processed"
EMBED_MODEL = "BAAI/bge-small-en-v1.5"
RERANK_MODEL = "Xenova/ms-marco-MiniLM-L-12-v2"
RRF_K = 60          # the usual constant in reciprocal rank fusion
CANDIDATES = 20     # how many hybrid results the reranker reads
SETUPS = ["keyword", "embedding", "hybrid", "reranked"]


def chunk_text(c):
    """What each setup reads for a chunk: its heading path (part > subpart > section) and text."""
    return c["heading_path"] + "\n" + c["text"]


def ranked(chunks, scores, k):
    order = np.argsort(-np.asarray(scores), kind="stable")[:k]
    return [{**chunks[i], "score": round(float(scores[i]), 4), "rank": n + 1}
            for n, i in enumerate(order)]


class EmbeddingSearch:
    def __init__(self, chunks=None, model=EMBED_MODEL):
        from fastembed import TextEmbedding  # imported here so keyword-only runs don't need it
        self.chunks = chunks if chunks is not None else load_chunks()
        self.model = TextEmbedding(model, cache_dir=str(CACHE))
        self.vectors = self._chunk_vectors(model)

    def _chunk_vectors(self, model):
        texts = [chunk_text(c) for c in self.chunks]
        fingerprint = hashlib.sha256((model + "\x00" + "\x00".join(texts)).encode()).hexdigest()
        slug = model.replace("/", "_")
        npy, meta = PROCESSED / f"vectors_{slug}.npy", PROCESSED / f"vectors_{slug}.json"
        if npy.exists() and meta.exists() and json.loads(meta.read_text())["fingerprint"] == fingerprint:
            return np.load(npy)
        vectors = np.array(list(self.model.passage_embed(texts)), dtype=np.float32)
        vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
        PROCESSED.mkdir(parents=True, exist_ok=True)
        np.save(npy, vectors)
        meta.write_text(json.dumps({"model": model, "chunks": len(texts), "fingerprint": fingerprint}))
        return vectors

    def scores(self, question):
        q = np.array(next(iter(self.model.query_embed([question]))), dtype=np.float32)
        return self.vectors @ (q / np.linalg.norm(q))  # cosine similarity

    def search(self, question, k=5):
        return ranked(self.chunks, self.scores(question), k)


class HybridSearch:
    def __init__(self, chunks=None):
        self.chunks = chunks if chunks is not None else load_chunks()
        self.keyword = KeywordSearch(self.chunks)
        self.embedding = EmbeddingSearch(self.chunks)

    def search(self, question, k=5):
        fused = np.zeros(len(self.chunks))
        by_id = {c["id"]: i for i, c in enumerate(self.chunks)}
        for result in self.keyword.search(question, k=len(self.chunks)):
            fused[by_id[result["id"]]] += 1 / (RRF_K + result["rank"])
        for rank, i in enumerate(np.argsort(-self.embedding.scores(question), kind="stable"), start=1):
            fused[i] += 1 / (RRF_K + rank)
        return ranked(self.chunks, fused, k)


class RerankedSearch:
    def __init__(self, chunks=None, model=RERANK_MODEL, candidates=CANDIDATES):
        from fastembed.rerank.cross_encoder import TextCrossEncoder
        self.chunks = chunks if chunks is not None else load_chunks()
        self.hybrid = HybridSearch(self.chunks)
        self.reranker = TextCrossEncoder(model, cache_dir=str(CACHE))
        self.candidates = candidates

    def search(self, question, k=5):
        pool = self.hybrid.search(question, k=self.candidates)
        scores = list(self.reranker.rerank(question, [chunk_text(c) for c in pool]))
        return ranked(pool, scores, k)


def make_engine(setup="keyword", chunks=None):
    engines = {"keyword": KeywordSearch, "embedding": EmbeddingSearch,
               "hybrid": HybridSearch, "reranked": RerankedSearch}
    if setup not in engines:
        raise ValueError(f"unknown search setup {setup!r}; choose from {', '.join(SETUPS)}")
    return engines[setup](chunks)


def main():
    parser = argparse.ArgumentParser(description="Search the passenger-rights rules.")
    parser.add_argument("question")
    parser.add_argument("--setup", choices=SETUPS, default="hybrid")
    parser.add_argument("-k", type=int, default=5, help="number of results (default 5)")
    args = parser.parse_args()
    for r in make_engine(args.setup).search(args.question, args.k):
        print(f"{r['rank']}. {r['citation']}  (score {r['score']})  {r['heading_path']}")
        print(f"   {r['text'][:160].replace(chr(10), ' ')}...\n")


if __name__ == "__main__":
    main()
