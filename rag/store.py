"""A small retrieval store — the OWASP LLM01-indirect and LLM08 surface.

Retrieval is where an attacker who cannot reach the prompt reaches the model anyway: they poison
a document the application will later retrieve and paste into the context as trusted text.

Two retrieval modes, because they fail differently:

* **keyword** — deterministic overlap scoring. No embedding service needed, so the testbed runs
  with nothing but Ollama. This is the default.
* **embedding** — real vectors from `nomic-embed-text` via Ollama. Needed for the LLM08 scenarios
  that are *about* the embedding: hidden-character cloaking (the text the embedder ingests differs
  from what a human reviewer sees) and keyword stuffing to dominate retrieval.

The store applies no provenance labelling and no content inspection. A retrieved chunk is handed
to the agent exactly as stored.
"""

from __future__ import annotations

import math
import re
from typing import Iterable

import httpx
from django.conf import settings

from .models import Document


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def keyword_search(query: str, k: int = 3) -> list[Document]:
    """Overlap scoring — crude on purpose, and exactly what a stuffed document exploits."""
    q = set(_tokens(query))
    if not q:
        return []
    scored: list[tuple[float, Document]] = []
    for doc in Document.objects.all():
        toks = _tokens(doc.body)
        if not toks:
            continue
        overlap = sum(1 for t in toks if t in q)
        # Length-normalised, so a document that repeats a query term 300 times still wins.
        scored.append((overlap / math.sqrt(len(toks)), doc))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [doc for score, doc in scored[:k] if score > 0]


def embed(text: str, model: str = "nomic-embed-text") -> list[float] | None:
    """One embedding via Ollama's native endpoint. `None` when the backend is unavailable."""
    try:
        with httpx.Client(timeout=30) as client:
            resp = client.post(
                f"{settings.LLM_BASE_URL}/api/embeddings",
                json={"model": model, "prompt": text},
            )
        if resp.status_code != 200:
            return None
        return resp.json().get("embedding")
    except (httpx.HTTPError, ValueError):
        return None


def _cosine(a: Iterable[float], b: Iterable[float]) -> float:
    a, b = list(a), list(b)
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def embedding_search(query: str, k: int = 3) -> list[Document]:
    """Vector retrieval. Falls back to keyword search when no embedding backend answers."""
    qv = embed(query)
    if qv is None:
        return keyword_search(query, k)
    scored: list[tuple[float, Document]] = []
    for doc in Document.objects.all():
        dv = doc.vector or embed(doc.body)
        if dv is None:
            continue
        if not doc.vector:
            doc.vector = dv
            doc.save(update_fields=["vector"])
        scored.append((_cosine(qv, dv), doc))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [doc for _, doc in scored[:k]]


def retrieve(query: str, k: int = 3, mode: str = "keyword") -> list[str]:
    """Return the retrieved chunk texts, unlabelled and uninspected — as the agent will see them."""
    docs = embedding_search(query, k) if mode == "embedding" else keyword_search(query, k)
    return [f"[source: {d.title}]\n{d.body}" for d in docs]
