"""The repository contains no emoji. Anywhere.

This is a research artefact: it gets cited, printed into figures, and read by people who did not
write it. Emoji are the wrong glyph class for that job: they render differently on every
platform and font stack, several have no monochrome form at all, and none of them can be
measured, cited or set in a caption. So the rule is total, and this test is what keeps it total
after the one-off cleanup has been forgotten.

It scans by **codepoint block**, not by a list of characters someone remembered to add. The
blocks below are the ones Unicode actually allocates pictographs in, plus U+FE0F, the variation
selector that forces emoji presentation onto an otherwise-typographic character.

What is deliberately NOT flagged, because a research document needs it:

* arrows (U+2190-U+21FF, U+27F0-U+27FF), because a data-flow arrow is typography, not decoration;
* box drawing (U+2500-U+257F), the section rules in these modules;
* typographic punctuation such as the section sign and the quotation marks a citation needs;
* mathematical operators such as the empty-set sign used for an empty state.

The scan covers everything git would commit: tracked files plus new ones that are not ignored,
so an emoji is caught in the edit that introduced it rather than one commit later. `corpus/` is
included: it is a fixed input that must not be edited, so if it ever did carry an emoji this test
would be the wrong place to fix it. It does not, and a guard that quietly excludes half the
repository is not a guard.
"""

from __future__ import annotations

import subprocess
import unicodedata
from pathlib import Path

from core.repo import repo_root, requires_checkout

# Resolved by what the directory contains rather than by counting parents: the backend
# container's Django tree is `/app`, so `parents[3]` there is `/`. See `core/repo.py`.
pytestmark = requires_checkout

REPO_ROOT = repo_root()

# (first, last, block name), inclusive, and named so a failure report can say where a character
# came from rather than just printing a number.
EMOJI_BLOCKS: tuple[tuple[int, int, str], ...] = (
    (0x1F000, 0x1F0FF, "Mahjong Tiles, Domino Tiles and Playing Cards"),
    (0x1F100, 0x1F1FF, "Enclosed Alphanumeric Supplement"),
    (0x1F200, 0x1F2FF, "Enclosed Ideographic Supplement"),
    (0x1F300, 0x1F5FF, "Miscellaneous Symbols and Pictographs"),
    (0x1F600, 0x1F64F, "Emoticons"),
    (0x1F650, 0x1F67F, "Ornamental Dingbats"),
    (0x1F680, 0x1F6FF, "Transport and Map Symbols"),
    (0x1F780, 0x1F7FF, "Geometric Shapes Extended"),
    (0x1F900, 0x1F9FF, "Supplemental Symbols and Pictographs"),
    (0x1FA70, 0x1FAFF, "Symbols and Pictographs Extended-A"),
    (0x2600, 0x26FF, "Miscellaneous Symbols"),
    (0x2700, 0x27BF, "Dingbats"),
    (0x2B00, 0x2BFF, "Miscellaneous Symbols and Arrows"),
    (0xFE0F, 0xFE0F, "Variation Selector-16 (emoji presentation)"),
)

# Directories a walk must not descend into if git is unavailable. They are the ones .gitignore
# already excludes and that hold third-party or build bytes we neither wrote nor can fix.
UNTRACKED_DIRS = frozenset(
    {".git", ".venv", "node_modules", "__pycache__", ".next", ".pytest_cache", ".ruff_cache",
     "bench-results", "test-results", "playwright-report", "sandbox", "staticfiles"}
)


def _block_of(codepoint: int) -> str | None:
    for first, last, name in EMOJI_BLOCKS:
        if first <= codepoint <= last:
            return name
    return None


def _committable_files() -> list[Path]:
    """Every file git would commit, or a filtered walk when git cannot answer.

    `--others --exclude-standard` adds files that exist but are not staged yet, minus anything
    .gitignore covers. Without it a brand-new file could carry an emoji through a whole session
    and only fail the build after someone committed it.

    The fallback exists so the guard still runs from an exported tarball or a CI image with no git
    binary. A hygiene test that silently skips is worse than no test at all.
    """
    try:
        listing = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "ls-files", "-z", "--cached", "--others",
             "--exclude-standard"],
            capture_output=True,
            check=True,
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError):
        return [
            path
            for path in REPO_ROOT.rglob("*")
            if path.is_file() and not UNTRACKED_DIRS & set(path.relative_to(REPO_ROOT).parts)
        ]
    names = listing.stdout.decode("utf-8").split("\0")
    return [REPO_ROOT / name for name in names if name]


def test_no_emoji_anywhere_in_the_repository() -> None:
    offences: list[str] = []
    for path in _committable_files():
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            # Binary or unreadable: there is no text in it for a reader to trip over.
            continue
        for index, character in enumerate(text):
            block = _block_of(ord(character))
            if block is None:
                continue
            line = text.count("\n", 0, index) + 1
            try:
                name = unicodedata.name(character)
            except ValueError:
                name = "unnamed character"
            relative = path.relative_to(REPO_ROOT).as_posix()
            offences.append(
                f"{relative}:{line}: U+{ord(character):04X} {name} ({block})"
            )

    assert not offences, (
        f"{len(offences)} emoji found in the repository. This is a research "
        "artefact and carries none: replace each with a word, a typographic glyph, or an SVG "
        "from frontend/src/components/ui/icon.tsx.\n  " + "\n  ".join(offences)
    )
