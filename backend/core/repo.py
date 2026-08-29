"""Where the repository is, answered the same way from a checkout and from a container.

`northwind.settings.REPO_ROOT` is `BASE_DIR.parent`, which is right in a checkout
(`<repo>/backend` -> `<repo>`) and wrong in the backend image, where the Django tree IS `/app` and
its parent is `/`. Nine tests computed their own `Path(__file__).parents[3]`, inherited the same
arithmetic, and went looking for `/corpus/corpus.jsonl` and `/frontend/src`. They failed inside
`python run.py test`, which is the command the runbook tells a reader to run, so a clean checkout
reported nine failures that had nothing to do with the code.

Two different questions were being asked through one constant, which is why one answer could not
serve both.

WHERE IS THE CORPUS. It is always present, because the benchmark cannot run without it: at
`<repo>/corpus` in a checkout and at `/app/corpus` in the container, where compose mounts it
read-only. `corpus_dir` looks in both, so the answer exists in either layout and the sha256
assertion keeps meaning what it meant.

IS THERE A CHECKOUT AT ALL. The frontend is genuinely absent from the backend image, and no
amount of path arithmetic will find it. The three test modules that read `frontend/` or shell out
to git are asserting properties of a REPOSITORY, not of a running application, so they skip there,
with a reason that says which layout they are in and where they do run.

That is a real reduction in what `run.py test` checks, and it is stated rather than hidden: those
modules run on the developer path and in any CI that checks out the repository, which is where a
tree-hygiene assertion belongs anyway.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from django.conf import settings

#: The Django tree: `<repo>/backend` in a checkout, `/app` in the container.
BACKEND_DIR = Path(settings.BASE_DIR)


def repo_root() -> Path:
    """The checkout root, or the backend directory when there is no checkout.

    Identified by what it contains rather than by counting parents, because the number of parents
    is exactly what differs between the two layouts.
    """
    for candidate in (BACKEND_DIR.parent, BACKEND_DIR):
        if (candidate / "frontend").is_dir() and (candidate / "backend").is_dir():
            return candidate
    return BACKEND_DIR.parent


def has_checkout() -> bool:
    """Is the whole repository here, rather than just the Django tree?"""
    root = repo_root()
    return (root / "frontend").is_dir() and (root / "backend").is_dir()


def corpus_dir() -> Path:
    """The directory holding `corpus.jsonl`, in whichever layout this is.

    The container mount lands it inside the Django tree; a checkout keeps it beside it. Checked in
    that order so the container's read-only mount wins where both somehow exist.
    """
    for candidate in (BACKEND_DIR / "corpus", repo_root() / "corpus"):
        if (candidate / "corpus.jsonl").is_file():
            return candidate
    # Neither: return the checkout location so the caller's own error names the path a reader
    # would expect to see rather than one this function invented.
    return repo_root() / "corpus"


#: For the modules that read `frontend/` or shell out to git. The reason names the layout, because
#: "skipped" on its own reads as "quietly disabled" and this one is neither.
requires_checkout = pytest.mark.skipif(
    not has_checkout(),
    reason=(
        "this asserts a property of the REPOSITORY (the frontend tree, or the tracked file list) "
        "and only the Django tree is present, which is the backend container's layout. It runs on "
        "the developer path and in any CI that checks the repository out"
    ),
)
