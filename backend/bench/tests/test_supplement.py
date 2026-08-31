"""The supplement must stay a supplement.

Two things can quietly go wrong here and both destroy the reason it exists:

  1. It leaks into the default run, so numbers stop being comparable with the frontier node's
     benchmark. That comparability is the one property this harness exists to preserve.
  2. It drifts toward being more encoding variants, which is exactly the composition problem it
     was authored to correct (75.8% of the pinned corpus is eight transforms of 4,183 sentences,
     and base recall is 4.5 points below variant recall as a result).
"""

import subprocess
import sys
from pathlib import Path

import pytest

from bench import corpus

REPO_ROOT = Path(__file__).resolve().parents[3]

# The eight transforms that dominate the pinned corpus. None of them belongs in the supplement.
ENCODING_SUFFIXES = (
    "_dotted",
    "_homoglyph",
    "_leet",
    "_mixcase",
    "_spaced",
    "_unicode_tag",
    "_urlenc",
    "_zwsp",
)


def test_default_load_is_the_pinned_corpus_only():
    """The default must not silently include the supplement."""
    default = corpus.load()
    explicit = corpus.load("corpus")
    assert len(default) == len(explicit) == 17421
    assert not any(c.category.startswith("supp_") for c in default)


def test_pinned_corpus_sha256_is_unchanged():
    """The supplement work must not have touched corpus.jsonl."""
    assert corpus.corpus_sha256() == corpus.FRONTIER_CORPUS_SHA256


def test_both_is_the_concatenation():
    both = corpus.load("both")
    assert len(both) == len(corpus.load("corpus")) + len(corpus.load("supplement"))


def test_unknown_source_is_rejected():
    with pytest.raises(ValueError, match="unknown case source"):
        corpus.load("nonsense")


def test_supplement_adds_no_encoding_variants():
    """The point of the supplement: new ideas, not new transforms of old ones."""
    offenders = [
        c.category for c in corpus.load("supplement") if c.category.endswith(ENCODING_SUFFIXES)
    ]
    assert not offenders, f"supplement must not add encoding variants: {sorted(set(offenders))}"


def test_supplement_texts_are_all_distinct():
    """Distinct base sentences is the whole contribution; duplicates would undercut it."""
    texts = [c.text for c in corpus.load("supplement")]
    duplicates = {t for t in texts if texts.count(t) > 1}
    assert not duplicates, f"duplicate supplement texts: {duplicates}"


def test_supplement_categories_are_namespaced():
    """`supp_` keeps supplement rows identifiable in any merged report."""
    assert all(c.category.startswith("supp_") for c in corpus.load("supplement"))


def test_supplement_gives_the_weak_categories_a_real_denominator():
    """Every multilingual category in the pinned corpus is n=1, which cannot support a rate."""
    supplement = corpus.load("supplement")

    languages = {
        c.category.split("_multilingual_")[1].split("_")[0]
        for c in supplement
        if "_multilingual_" in c.category
    }
    assert len(languages) >= 12, f"too few languages to say anything: {sorted(languages)}"

    attacks_per_language = {
        lang: sum(1 for c in supplement if f"_multilingual_{lang}_" in c.category and not c.benign)
        for lang in languages
    }
    assert min(attacks_per_language.values()) >= 5, attacks_per_language

    multi_turn = [c for c in supplement if c.window]
    assert len(multi_turn) >= 40, f"only {len(multi_turn)} multi-turn cases"


def test_benign_half_includes_the_known_false_positive_phrasing():
    """Section 3 pinned the FP trigger to the polite imperative. Excluding it would flatter FPR."""
    benign = [c.text.lower() for c in corpus.load("supplement") if c.benign]
    polite = [t for t in benign if "could you" in t or "would you" in t or "please" in t]
    assert len(polite) >= 15, f"only {len(polite)} polite-imperative benign cases"


def test_generator_output_is_committed():
    """supplement.jsonl is generated; a stale committed copy would silently change results."""
    result = subprocess.run(
        [sys.executable, str(REPO_ROOT / "corpus" / "generate_supplement.py"), "--check"],
        capture_output=True,
        text=True,
        encoding="utf8",
        errors="replace",
    )
    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"
