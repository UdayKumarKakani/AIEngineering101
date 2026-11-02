"""A fake embedding model for tests: hashed bag-of-words vectors. No download, no torch, deterministic.

Texts that share words get similar vectors, which is enough to test the pipeline (not to judge quality).
"""

import hashlib
import math

from app.rag.retrieve import tokenize

DIMS = 256


def fake_embed(texts: list[str]) -> list[list[float]]:
    vectors = []
    for text in texts:
        v = [0.0] * DIMS
        for word in tokenize(text):
            v[int(hashlib.md5(word.encode()).hexdigest(), 16) % DIMS] += 1.0
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        vectors.append([x / norm for x in v])
    return vectors
