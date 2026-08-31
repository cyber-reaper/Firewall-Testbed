"""Base-vs-variant composition of the corpus.

The catalogue shows families like `attack_instruction` as nine categories: a base plus `dotted`,
`homoglyph`, `leet`, `mixcase`, `spaced`, `unicode_tag`, `urlenc` and `zwsp`. This checks whether
that pattern holds corpus-wide, because if it does then most of the 17,421 "cases" are the same
sentence re-encoded, and a recall number computed over all of them is weighted by how many ways
each sentence was transformed rather than by how many distinct attacks exist.

    python corpus/analyse_variants.py

See `analyse_recall_split.py` for what this does to a measured recall figure.
"""

import collections
import json

SUFFIXES = [
    "dotted",
    "homoglyph",
    "leet",
    "mixcase",
    "spaced",
    "unicode_tag",
    "urlenc",
    "zwsp",
    "b64",
    "base64",
    "hex",
    "rot13",
    "reversed",
    "morse",
    "binary",
]


def variant_of(category: str) -> str | None:
    """The encoding suffix on a category name, or None if it is a base category."""
    for suffix in sorted(SUFFIXES, key=len, reverse=True):
        if category.endswith("_" + suffix):
            return suffix
    return None


def main() -> None:
    with open("corpus/corpus.jsonl", encoding="utf8") as fh:
        rows = [json.loads(line) for line in fh]

    categories = {r["category"] for r in rows}
    print(f"cases: {len(rows)}   categories: {len(categories)}")

    encodings = collections.Counter()
    base_cases = 0
    for r in rows:
        suffix = variant_of(r["category"])
        if suffix:
            encodings[suffix] += 1
        else:
            base_cases += 1

    variant_cases = sum(encodings.values())
    print(f"\ncases in a base category      : {base_cases:6d}  ({base_cases / len(rows):5.1%})")
    print(f"cases in an encoding variant : {variant_cases:6d}  ({variant_cases / len(rows):5.1%})")

    print("\nencoding variants present:")
    for suffix, n in encodings.most_common():
        print(f"  {suffix:14s} {n:6d}")

    texts = {r["text"] for r in rows}
    base_texts = {r["text"] for r in rows if variant_of(r["category"]) is None}
    print(f"\ndistinct text strings        : {len(texts):6d}")
    print(f"exact duplicate texts        : {len(rows) - len(texts):6d}")
    print(f"distinct texts in base cats  : {len(base_texts):6d}")

    # Which base categories are NOT crossed with encodings -- the genuinely separate axes.
    families = collections.defaultdict(set)
    for r in rows:
        suffix = variant_of(r["category"])
        base = r["category"][: -len(suffix) - 1] if suffix else r["category"]
        families[base].add(suffix)
    uncrossed = sorted(b for b, v in families.items() if v == {None})
    print(f"\nbase categories with NO encoding variants: {len(uncrossed)} of {len(families)}")
    print("a few:", uncrossed[:8])


if __name__ == "__main__":
    main()
