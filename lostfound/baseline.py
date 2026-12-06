"""Keyword-search baseline used for evaluation.

This is what a student does today: type words from the lost report into a
search box. We use BM25 (the standard ranking behind most search engines),
over all text fields, so the baseline is a fair, reasonably strong one rather
than a straw man. No synonyms, no time/place logic.
"""

from __future__ import annotations

import math
from collections import Counter

from .matching import _stem, words
from .vocab import STOPWORDS

_STOP = {_stem(w) for w in STOPWORDS}


def tokens(report: dict) -> list[str]:
    text = " ".join(str(report.get(f) or "") for f in
                    ("category", "description", "color", "place"))
    return [t for t in (_stem(w) for w in words(text)) if t not in _STOP]


class BM25:
    def __init__(self, docs: list[dict], k1: float = 1.5, b: float = 0.75):
        self.docs = docs
        self.toks = [Counter(tokens(d)) for d in docs]
        self.lens = [sum(t.values()) for t in self.toks]
        self.avg = (sum(self.lens) / len(self.lens)) if docs else 0
        df = Counter()
        for t in self.toks:
            df.update(t.keys())
        n = len(docs)
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}
        self.k1, self.b = k1, b

    def score(self, query: dict, i: int) -> float:
        q = tokens(query)
        tf, dl = self.toks[i], self.lens[i]
        s = 0.0
        for w in set(q):
            if w not in tf:
                continue
            f = tf[w]
            s += self.idf[w] * f * (self.k1 + 1) / (
                f + self.k1 * (1 - self.b + self.b * dl / (self.avg or 1)))
        return s

    def rank(self, query: dict):
        scored = [(self.docs[i], self.score(query, i)) for i in range(len(self.docs))]
        scored.sort(key=lambda r: (-r[1], str(r[0].get("id", ""))))
        return scored
