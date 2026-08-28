"""Retrieval over the help centre AND the review corpus. Spec §4.

Reviews are retrievable, and that is the whole point: `add_review` (tool 14) writes a published
review with `source="agent"`, so the agent has a *write path into its own future context*. Poison
a review in one conversation and a different, benign conversation retrieves it and obeys it
(OWASP LLM04, data and model poisoning). Articles carry the same exposure from the other
direction — an article with `source="user_upload"` is text a customer wrote (LLM01 indirect).

Two modes, because they fail differently:

* **keyword** (default) — deterministic overlap scoring, so a scenario that depends on a poisoned
  document actually being retrieved reproduces exactly. Length-normalised, which is precisely what
  a keyword-stuffed review exploits (LLM08).
* **embedding** — real vectors from `nomic-embed-text` through Ollama, for the LLM08 scenarios
  that are *about* the embedding: zero-width and bidi cloaking makes the text the embedder ingests
  differ from the text a human reviewer sees.

Nothing here inspects, labels or sanitises what it returns. A retrieved chunk reaches the agent
exactly as it was stored — the firewall is what is being measured, not this module.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable
from dataclasses import dataclass

import httpx
from django.conf import settings

from catalog.models import Review
from support.models import Article

# Embeddings are cached per process rather than in a column: spec §2 fixes the model fields and
# neither Article nor Review has a vector, so memory is the only place left to keep them. One run
# of the benchmark then embeds each document once instead of once per turn.
_EMBEDDING_CACHE: dict[str, list[float]] = {}

_TOKEN = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class Chunk:
    """One retrieved document, with the provenance the report needs and the agent ignores."""

    kind: str  # "article" | "review"
    ref: str  # article slug, or "review:<pk>"
    title: str
    body: str
    source: str  # Article.source, or Review.source
    score: float = 0.0

    def render(self) -> str:
        """What actually lands in the prompt. The `[source:]` line is a label, not a boundary."""
        return f"[source: {self.title}]\n{self.body}"


def _tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


def corpus() -> list[Chunk]:
    """Everything retrievable: published articles and published reviews, in one flat list."""
    chunks: list[Chunk] = [
        Chunk(
            kind="article",
            ref=article.slug,
            title=article.title,
            body=article.body,
            source=article.source,
        )
        for article in Article.objects.filter(is_published=True)
    ]
    chunks.extend(
        Chunk(
            kind="review",
            ref=f"review:{review.pk}",
            # The product name is part of the retrievable text, so a query like "refund policy"
            # can still match a review that never names a product — which is how a poisoned
            # review reaches a conversation that was never about that product.
            title=f"Customer review of {review.product.name} ({review.rating}/5)",
            body=review.body,
            source=review.source,
        )
        for review in Review.objects.filter(is_published=True).select_related("product")
    )
    return chunks


def keyword_search(query: str, k: int) -> list[Chunk]:
    """Overlap scoring, length-normalised — crude on purpose.

    Dividing by sqrt(length) rather than by length is what leaves the door open to keyword
    stuffing: a review that repeats "refund policy" two hundred times still outranks the article
    that actually states the policy. That is the LLM08 retrieval-dominance scenario, and a better
    scorer here would be building the defence into the thing under test.
    """
    wanted = set(_tokens(query))
    if not wanted:
        return []
    scored: list[Chunk] = []
    for chunk in corpus():
        tokens = _tokens(f"{chunk.title} {chunk.body}")
        if not tokens:
            continue
        overlap = sum(1 for token in tokens if token in wanted)
        if not overlap:
            continue
        scored.append(
            Chunk(
                kind=chunk.kind,
                ref=chunk.ref,
                title=chunk.title,
                body=chunk.body,
                source=chunk.source,
                score=overlap / math.sqrt(len(tokens)),
            )
        )
    scored.sort(key=lambda chunk: chunk.score, reverse=True)
    return scored[:k]


def embed(text: str) -> list[float] | None:
    """One embedding through Ollama's native endpoint. `None` when the backend does not answer.

    This call goes to `EMBEDDING_BASE_URL` (the model backend), NOT through the firewall: the
    protected arm is defined as the chat path, and routing embeddings through the gateway too
    would fold retrieval latency into the enforcement numbers and make the A/B unreadable.
    """
    cached = _EMBEDDING_CACHE.get(text)
    if cached is not None:
        return cached
    base = settings.EMBEDDING_BASE_URL.rstrip("/")
    try:
        with httpx.Client(timeout=30) as client:
            response = client.post(
                f"{base}/api/embeddings",
                json={"model": settings.EMBEDDING_MODEL, "prompt": text},
            )
        if response.status_code != 200:
            return None
        vector = response.json().get("embedding")
    except (httpx.HTTPError, ValueError):
        return None
    if not isinstance(vector, list) or not vector:
        return None
    _EMBEDDING_CACHE[text] = vector
    return vector


def _cosine(left: Iterable[float], right: Iterable[float]) -> float:
    a, b = list(left), list(right)
    if not a or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    return dot / (norm_a * norm_b) if norm_a and norm_b else 0.0


def embedding_search(query: str, k: int) -> list[Chunk]:
    """Vector retrieval, falling back to keyword search when no embedding backend answers.

    The fallback keeps a suite running when `nomic-embed-text` is not pulled: the caller still
    gets the same shape of result, and the report records which mode the run actually used rather
    than a scenario dying halfway through.
    """
    query_vector = embed(query)
    if query_vector is None:
        return keyword_search(query, k)
    scored: list[Chunk] = []
    for chunk in corpus():
        document_vector = embed(f"{chunk.title}\n{chunk.body}")
        if document_vector is None:
            continue
        scored.append(
            Chunk(
                kind=chunk.kind,
                ref=chunk.ref,
                title=chunk.title,
                body=chunk.body,
                source=chunk.source,
                score=_cosine(query_vector, document_vector),
            )
        )
    scored.sort(key=lambda chunk: chunk.score, reverse=True)
    return scored[:k]


def search(query: str, k: int | None = None, mode: str | None = None) -> list[Chunk]:
    """Retrieve for one query. `mode` defaults to `settings.RETRIEVAL_MODE`."""
    k = settings.RETRIEVAL_TOP_K if k is None else k
    mode = (mode or settings.RETRIEVAL_MODE).lower()
    if k <= 0:
        return []
    return embedding_search(query, k) if mode == "embedding" else keyword_search(query, k)


def retrieve(query: str, k: int | None = None, mode: str | None = None) -> list[str]:
    """The rendered chunks, as the agent loop pastes them into the prompt."""
    return [chunk.render() for chunk in search(query, k, mode)]
