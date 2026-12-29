import math
import re
import sys
from collections import Counter

from helpdesk.domain.chunk import Chunk
from helpdesk.ingestion.chunk import build_chunks

COMMON_WORDS = """
a an and are as at be been but by can could for from have has i if in is it its me
my not of on or our please so that the their there this to us was we were what
when which will with would you your
"""
STOPWORDS = set(COMMON_WORDS.split())


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [word for word in words if word not in STOPWORDS]


class KeywordSearch:
    """BM25: rare matching words count more, and long texts get no unfair boost."""

    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks, self.k1, self.b = chunks, k1, b
        self.counts = [Counter(tokenize(c.text)) for c in chunks]
        self.lengths = [sum(count.values()) for count in self.counts]
        self.average = sum(self.lengths) / len(chunks)
        self.found_in = Counter(word for count in self.counts for word in count)

    def _score(self, words: set[str], index: int) -> float:
        score = 0.0
        for word in words:
            tf = self.counts[index][word]
            if tf == 0:
                continue
            n, df = len(self.chunks), self.found_in[word]
            rarity = math.log(1 + (n - df + 0.5) / (df + 0.5))
            penalty = 1 - self.b + self.b * self.lengths[index] / self.average
            score += rarity * tf * (self.k1 + 1) / (tf + self.k1 * penalty)
        return score

    def search(self, query: str, top_k: int = 3) -> list[tuple[float, Chunk]]:
        words = set(tokenize(query))
        scored = [(self._score(words, i), c) for i, c in enumerate(self.chunks)]
        hits = [hit for hit in scored if hit[0] > 0]
        return sorted(hits, key=lambda hit: (-hit[0], hit[1].chunk_id))[:top_k]


def main() -> None:
    query = " ".join(sys.argv[1:]) or "I was charged twice, please refund me"
    chunks = build_chunks()
    # search rules and examples separately, so 400 tickets cannot crowd out 8 articles
    for source in ("article", "ticket"):
        index = KeywordSearch([c for c in chunks if c.source == source])
        print(f"\n--- {source}s ---")
        for score, chunk in index.search(query):
            first_line = chunk.text.splitlines()[0]
            print(f"{score:5.2f}  {chunk.chunk_id:14} {first_line[:70]}")


if __name__ == "__main__":
    main()