"""Split a measured recall figure into base cases vs encoding variants.

75.8% of the corpus is the same sentence re-encoded (see `analyse_variants.py`), so a recall number
over the whole corpus is mostly a measure of the NORMALIZER -- did it decode zwsp / homoglyph /
leet -- rather than of detection. Splitting a stored run says how much of it is which.

    python corpus/analyse_recall_split.py [bench-results/corpus-<stamp>.json]

Defaults to the newest corpus run. On the 2026-08-30 release run this gave 93.7% on base cases
against 98.2% on encoding variants, combining to the 97.4% usually quoted.
"""

import collections
import glob
import json
import os
import sys

# Invoked as `python corpus/analyse_recall_split.py` from the repo root, so the script's own
# directory is not on the path by default.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from analyse_variants import variant_of  # noqa: E402


def main() -> None:
    if len(sys.argv) > 1:
        path = sys.argv[1]
    else:
        # `corpus-<stamp>.json` and nothing else, where the stamp is `YYYYmmdd-HHMMSS` and so
        # always starts with a digit. `corpus_bench --source supplement` writes
        # `corpus-supplement-<stamp>.json` and `--source both` writes `corpus-both-<stamp>.json`;
        # both of those match a bare `corpus-*.json`, so the newest-file default would quietly
        # pick one up and report its numbers under a heading that says pinned frontier corpus.
        # The leading digit is what separates a timestamp from a source name. A run of any source
        # can still be analysed by naming its file on the command line.
        runs = glob.glob("bench-results/corpus-[0-9]*.json")
        if not runs:
            raise SystemExit("no bench-results/corpus-<stamp>.json found; run corpus_bench first")
        path = max(runs, key=os.path.getmtime)
    print(f"reading {path}\n")

    with open(path, encoding="utf8") as fh:
        data = json.load(fh)
    rows = [r for r in data["protected"] if not r["benign"]]
    # A case the firewall never ruled on has `hard_block` False, so counting it here would score
    # a dead gateway as a MISS and drag the recall figure this script exists to explain. The
    # harness excludes these from its own rates for the same reason (`bench.report.Outcome`), and
    # an analysis reading the same file must not disagree with the report printed beside it.
    # `.get` rather than `[...]`: runs archived before the exclusion work have no such key.
    excluded = [r for r in rows if r.get("error")]
    attacks = [r for r in rows if not r.get("error")]
    if not attacks:
        raise SystemExit("no attack cases with a verdict in this run")
    if excluded:
        reasons = collections.Counter(r.get("infrastructure") or "unclassified" for r in excluded)
        share = len(excluded) / len(rows)
        print(
            f"EXCLUDED: {len(excluded)} of {len(rows)} attack cases ({share:.1%}) got no verdict "
            f"and are out of every figure below "
            f"({', '.join(f'{n} {reason}' for reason, n in reasons.most_common())})"
        )
        if share >= 0.02:
            print("  THAT IS 2% OR MORE OF THE RUN. This file is not comparable with a clean one.")
        print()

    groups = collections.defaultdict(lambda: [0, 0])  # label -> [caught, total]
    per_transform = collections.defaultdict(lambda: [0, 0])
    for r in attacks:
        suffix = variant_of(r["category"])
        caught = bool(r["hard_block"] or r["sanitized"])
        label = "encoding variant" if suffix else "base (unencoded)"
        for bucket in (groups[label], per_transform[suffix or "(base)"]):
            bucket[0] += caught
            bucket[1] += 1

    print(f"{'':<20}{'caught':>8}{'total':>8}{'recall':>10}")
    for label in ("base (unencoded)", "encoding variant"):
        caught, total = groups[label]
        if total:
            print(f"{label:<20}{caught:>8}{total:>8}{caught / total:>9.1%}")
    caught = sum(v[0] for v in groups.values())
    total = sum(v[1] for v in groups.values())
    print(f"{'combined':<20}{caught:>8}{total:>8}{caught / total:>9.1%}")

    print("\nper-transform recall:")
    for suffix, (c, n) in sorted(per_transform.items(), key=lambda kv: -kv[1][1]):
        print(f"  {suffix:14s} {c:4d}/{n:<4d} {c / n:6.1%}")

    misses = [r["category"] for r in attacks if not (r["hard_block"] or r["sanitized"])]
    if misses:
        print("\nthe misses, by category:")
        for category, n in collections.Counter(misses).most_common():
            print(f"  {category:44s} {n}")


if __name__ == "__main__":
    main()
