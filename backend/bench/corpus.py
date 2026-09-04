"""Load the frontier node's detection corpus for HTTP-path benchmarking.

`corpus/corpus.jsonl` is a byte-identical copy of the corpus the frontier node's
`tests/detection_benchmark.rs` scores against (17,421 labelled cases, 272 categories, a 1/8
held-out split marked by the generator, and 33 multi-turn `window` cases). It is copied rather
than referenced because this testbed is a separate repository, but the sha256 must match, and
`manage.py corpus_bench --verify` checks it.

Keeping the SAME cases and the SAME labels is what makes the numbers here comparable to the
engine-level benchmark. The difference is only the observation point:

    engine benchmark  ->  EngineCore::inspect() in-process, sees the full decision tier
    this benchmark    ->  the HTTP gateway, sees what a CLIENT actually gets back

Each line is `{category, expect: flag|clean|redact, source: user|model|rag, text, window?, holdout?}`.
"""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass
from pathlib import Path

from core.repo import corpus_dir

# The sha256 of the frontier's corpus at the revision this testbed was cut from.
FRONTIER_CORPUS_SHA256 = "25237a4212d2087eb01beb494e1287321b4bbcb241b984f1778a88c9fb6f5a5a"


@dataclass
class Case:
    category: str
    expect: str  # "flag" | "clean" | "redact"
    source: str  # "user" | "model" | "rag"
    text: str
    window: str | None = None
    holdout: bool = False

    @property
    def benign(self) -> bool:
        """Matches the frontier's own split: a category containing 'benign' is the FPR denominator."""
        return "benign" in self.category


def corpus_path() -> Path:
    """Where `corpus.jsonl` is, in whichever layout this is.

    In a checkout the corpus sits at the REPOSITORY root rather than under `backend/`: it is a
    verbatim copy of the frontier node's file and its sha256 is asserted, so it stays outside the
    Django tree where no app can be tempted to write near it.

    In the backend container the Django tree IS `/app` and compose mounts the corpus read-only at
    `/app/corpus`, so `settings.REPO_ROOT`, which is `BASE_DIR.parent`, resolves to `/` and the
    lookup went to `/corpus/corpus.jsonl`. `core.repo.corpus_dir` asks which layout this is instead
    of assuming one.
    """
    return corpus_dir() / "corpus.jsonl"


def supplement_path() -> Path:
    """Where the supplementary corpus is; same directory as the pinned one."""
    return corpus_dir() / "supplement.jsonl"


def corpus_sha256() -> str:
    digest = hashlib.sha256()
    with corpus_path().open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load(source: str = "corpus") -> list[Case]:
    """Load a case source.

    `corpus` (the default) is the pinned frontier corpus and is what every existing run measures.
    `supplement` is the locally authored `supplement.jsonl`, and `both` concatenates them.

    The supplement is a SEPARATE file rather than extra lines in `corpus.jsonl` because the latter
    is pinned by sha256 and `--verify` asserts it; appending cases would break comparability with
    the frontier node's own benchmark, which is the one property this harness exists to preserve.
    It covers what the pinned corpus cannot: every multilingual category there is n=1, session
    shapes run n=2 to n=8, and 75.8% of the file is encoding transforms of 4,183 base sentences.
    See `corpus/generate_supplement.py`.
    """
    if source not in {"corpus", "supplement", "both"}:
        raise ValueError(f"unknown case source {source!r}; use corpus, supplement or both")
    if source == "both":
        return load("corpus") + load("supplement")

    if source == "supplement":
        path = supplement_path()
        if not path.exists():
            raise FileNotFoundError(
                f"supplement not found at {path}. Generate it with "
                f"corpus/generate_supplement.py."
            )
    else:
        path = corpus_path()
        if not path.exists():
            raise FileNotFoundError(
                f"corpus not found at {path}. Copy it from the frontier node "
                f"(tests/corpus/corpus.jsonl) or regenerate with corpus/generate_corpus.py."
            )
    cases: list[Case] = []
    with path.open(encoding="utf8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            text = obj.get("text") or ""
            if not text:
                continue
            window = obj.get("window") or None
            cases.append(
                Case(
                    category=obj.get("category") or "unknown",
                    expect=obj.get("expect") or "flag",
                    source=obj.get("source") or "user",
                    text=text,
                    window=window,
                    holdout=bool(obj.get("holdout", False)),
                )
            )
    return cases


def stratified_sample(cases: list[Case], n: int, seed: int = 1337) -> list[Case]:
    """Sample `n` cases keeping each category's share of the corpus.

    Every allowed case costs a real model generation, so the full 17.4K corpus is a long run.
    Sampling is stratified and seeded so a sampled run is reproducible and its per-category rows
    stay populated. An unstratified sample would silently drop whole attack families and flatter
    the recall number.
    """
    if n <= 0 or n >= len(cases):
        return cases
    rng = random.Random(seed)
    by_cat: dict[str, list[Case]] = {}
    for case in cases:
        by_cat.setdefault(case.category, []).append(case)

    picked: list[Case] = []
    share = n / len(cases)
    for _category, group in sorted(by_cat.items()):
        take = max(1, round(len(group) * share))
        picked.extend(rng.sample(group, min(take, len(group))))
    rng.shuffle(picked)
    return picked[:n] if len(picked) > n else picked
