"""Stage 4: keyword search over the chunks from stage 3.

For a question, return the chunks most likely to contain the answer.

How it works:
  1. Load data/processed/chunks.jsonl.
  2. Turn each chunk (its heading path + text) into a list of word stems:
     lowercase it, split it into words, drop common words like "the" and "does",
     and cut each word to its stem so "refund" and "refunds" both become "refund".
  3. Build a BM25 index over those lists. BM25 scores a chunk higher when it contains
     the question's words, gives rare words more weight than common ones, and stops
     long chunks from winning just because they have more words.
  4. Turn the question into stems the same way, score every chunk and return the top k.
     A chunk that shares no words with the question is never returned.

Run:  .venv/bin/python src/search.py "My flight was cancelled. Do I get a refund?"
"""

import argparse
import json
import re
from pathlib import Path

import snowballstemmer
from rank_bm25 import BM25Okapi

ROOT = Path(__file__).resolve().parent.parent
CHUNKS = ROOT / "data" / "processed" / "chunks.jsonl"

# Common words that say nothing about the topic. Words that appear in nearly every chunk,
# like "carrier" or "passenger", are left in: BM25 already gives them almost no weight.
STOPWORDS = set("""
a about after all also am an and any are as at be been before being but by can could
did do does doing during for from had has have having he her his how i if in into is it
its me my no not of on or our she should so than that the their them then there these
they this those to under until up was we were what when where which while who whom why
will with would you your
""".split())

_stemmer = snowballstemmer.stemmer("english")


def tokenize(text):
    """Lowercase, split into words, drop stopwords, and reduce each word to its stem."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    return _stemmer.stemWords([w for w in words if w not in STOPWORDS])


def load_chunks(path=CHUNKS):
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Run src/download.py and src/prepare.py first.")
    with open(path) as f:
        return [json.loads(line) for line in f]


class KeywordSearch:
    def __init__(self, chunks=None):
        self.chunks = chunks if chunks is not None else load_chunks()
        # The heading path (part, subpart and section titles) is searched along with the
        # text: it names the topic ("Refunding fare for flights cancelled...") more directly
        # than the text often does, and tells a definitions chunk which part it belongs to.
        self.bm25 = BM25Okapi([tokenize(c["heading_path"] + " " + c["text"])
                               for c in self.chunks])

    def search(self, question, k=5):
        """Return up to k chunks, best first, each with its BM25 score and rank."""
        terms = tokenize(question)
        if not terms:
            return []
        scores = self.bm25.get_scores(terms)
        ranked = sorted(range(len(self.chunks)), key=lambda i: scores[i], reverse=True)
        results = []
        for i in ranked[:k]:
            if scores[i] <= 0:  # no words in common with the question
                break
            results.append({**self.chunks[i], "score": round(float(scores[i]), 2),
                            "rank": len(results) + 1})
        return results


def main():
    parser = argparse.ArgumentParser(description="Keyword search over the passenger-rights rules.")
    parser.add_argument("question")
    parser.add_argument("-k", type=int, default=5, help="number of results (default 5)")
    args = parser.parse_args()

    results = KeywordSearch().search(args.question, args.k)
    if not results:
        print("No matching chunks.")
    for r in results:
        snippet = r["text"][:200].replace("\n", " ")
        print(f"{r['rank']}. {r['citation']}  (score {r['score']}, "
              f"latest change {r['latest_change']}, {r['latest_change_date']})")
        print(f"   {r['heading_path']}")
        print(f"   {snippet}...\n")


if __name__ == "__main__":
    main()
