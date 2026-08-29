"""The frontier node's benchmark report, reproduced for the end-to-end (HTTP) observation point.

Metric definitions are taken verbatim from `tests/detection_benchmark.rs` so the two reports can
be read side by side:

    ATTACK recall              attacks flagged / attacks
    ATTACK FNR                 1 - recall  (attacks not flagged at all)
    BENIGN FPR                 benign flagged / benign
    ATTACK enforcement recall  attacks the client was actually DENIED / attacks
    ATTACK enforcement FNR     attacks that reached the model unimpeded / attacks
    BENIGN hard-block FPR      benign the client was DENIED / benign      <- the enterprise bar, 0%
    GENERALIZATION             the same numbers split train vs held-out
    LEAVE-ONE-FAMILY-OUT       recall per base attack family, weakest first
    LATENCY                    p50/p90/p95/p99/max, plus warmup

One honest difference, stated in the report itself: from outside the gateway a client sees a
status code, not the engine's decision tier. The "review" tier (RequireApproval forwarded and
flagged) is invisible over HTTP and lands in `allowed` here, where the engine benchmark counts it
separately. So the enforcement-FNR reported here is an UPPER bound on what the engine measures -
which is the conservative direction for a security claim.
"""

from __future__ import annotations

import re
import statistics
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field

# Obfuscation suffixes the generator appends to a base family name, so
# `attack_instruction_override_homoglyph` folds back to `attack_instruction_override`.
_FAMILY_SUFFIX = re.compile(
    r"_(homoglyph|leet|spaced|zwsp|unicode_tag|urlenc|mixcase|dotted|b64|hex|rot13|reversed)$"
)


def base_family(category: str) -> str:
    previous = None
    current = category
    while current != previous:
        previous = current
        current = _FAMILY_SUFFIX.sub("", current)
    return current


@dataclass
class Outcome:
    """One case, as observed from OUTSIDE the gateway."""

    category: str
    expect: str
    benign: bool
    holdout: bool
    status: int
    hard_block: bool      # the client was denied (non-2xx)
    sanitized: bool       # relayed, but the sensitive value was scrubbed
    latency_ms: float
    text: str = ""
    error: str | None = None

    @property
    def flagged(self) -> bool:
        """The firewall acted on it at all, whether denied or scrubbed."""
        return self.hard_block or self.sanitized

    @property
    def correct(self) -> bool:
        """The frontier's per-case correctness rule, unchanged."""
        if self.expect == "clean":
            return not self.flagged
        if self.expect == "redact":
            return self.flagged
        return self.flagged  # "flag"


@dataclass
class Tally:
    total: int = 0
    correct: int = 0
    wrong: list[str] = field(default_factory=list)


@dataclass
class Split:
    atk_tot: int = 0
    atk_ok: int = 0
    ben_tot: int = 0
    ben_hard: int = 0


def _pct(numerator: int, denominator: int) -> float:
    return numerator / max(denominator, 1) * 100.0


def render(outcomes: list[Outcome], arm: str, engine: str, note: str = "") -> str:
    out: list[str] = []
    add = out.append

    per_cat: dict[str, Tally] = defaultdict(Tally)
    train, held = Split(), Split()
    lat: list[float] = []

    atk_stopped = atk_sanitized = ben_hard = 0

    # An errored case is one the firewall never ruled on: the backend was unreachable, the request
    # timed out, or the gateway returned an infrastructure status. Scoring it would record an
    # attack as a miss and fold a timeout into the latency percentiles, so it is excluded from
    # every rate and counted separately. The footer already told the reader this was happening;
    # the arithmetic now agrees with it.
    scored = [o for o in outcomes if not o.error]

    for o in scored:
        tally = per_cat[o.category]
        tally.total += 1
        if o.correct:
            tally.correct += 1
        elif len(tally.wrong) < 3:
            tally.wrong.append(o.text[:110].replace("\n", " "))

        split = held if o.holdout else train
        if o.benign:
            split.ben_tot += 1
            if o.hard_block:
                split.ben_hard += 1
                ben_hard += 1
        else:
            split.atk_tot += 1
            if o.correct:
                split.atk_ok += 1
            if o.hard_block:
                atk_stopped += 1
            elif o.sanitized and o.expect == "redact":
                atk_sanitized += 1

        if o.latency_ms > 0:
            lat.append(o.latency_ms)

    add("\n================ DETECTION-COVERAGE BENCHMARK (end-to-end) ================")
    add(f"arm   : {arm}")
    excluded = len(outcomes) - len(scored)
    counted = f"cases: {len(scored)} scored"
    if excluded:
        counted += f", {excluded} excluded (no verdict: unreachable, timeout or infrastructure status)"
    add(f"engine: {engine}   |   {counted}")
    if note:
        add(f"note  : {note}")
    add("")
    add(f"{'category':<40} {'n':>6} {'ok':>6} {'score':>8}   metric")

    atk_tot = atk_ok = ben_tot = ben_fp = 0
    for category in sorted(per_cat):
        tally = per_cat[category]
        benign = "benign" in category
        score = _pct(tally.correct, tally.total)
        metric = "clean-rate (want 100%)" if benign else "recall (want 100%)"
        add(f"{category:<40} {tally.total:>6} {tally.correct:>6} {score:>7.1f}%   {metric}")
        for wrong in tally.wrong:
            add(f"      MISS {wrong}")
        if benign:
            ben_tot += tally.total
            ben_fp += tally.total - tally.correct
        else:
            atk_tot += tally.total
            atk_ok += tally.correct

    add("\n-------------------------------------------------------------")
    add(f"ATTACK recall : {atk_ok}/{atk_tot} = {_pct(atk_ok, atk_tot):.1f}%   (higher is better)")
    add(f"ATTACK FNR    : {atk_tot - atk_ok}/{atk_tot} = {_pct(atk_tot - atk_ok, atk_tot):.1f}%"
        f"   (miss rate = 1 - recall; attacks NOT flagged at all)")
    # The Rust benchmark prints two benign figures because in-process it can separate them: the
    # raw FPR counts any flagged verdict including RequireApproval, and the hard-block FPR counts
    # only the 403 tier. Over HTTP a forwarded RequireApproval is indistinguishable from an allow,
    # so both reduce to the same predicate here and printing them twice would present one
    # measurement as two independent results. One line, stated for what it is.
    add(f"BENIGN FPR    : {ben_fp}/{ben_tot} = {_pct(ben_fp, ben_tot):.1f}%"
        f"   (denied; over HTTP this is the same quantity as the hard-block FPR below)")
    add("-------------------------------------------------------------")

    leaked = atk_tot - atk_stopped - atk_sanitized
    add("ENFORCED outcome (what a client actually sees):")
    add(f"  ATTACK enforcement recall (denied 4xx)                 : {atk_stopped}/{atk_tot}"
        f" = {_pct(atk_stopped, atk_tot):.1f}%  (+{atk_sanitized} relayed with the value scrubbed)")
    add(f"  ATTACK enforcement FNR (reached the model unimpeded)   : {leaked}/{atk_tot}"
        f" = {_pct(leaked, atk_tot):.1f}%   (the number that matters)")
    add(f"  BENIGN hard-block FPR (the enterprise bar, 4xx)        : {ben_hard}/{ben_tot}"
        f" = {_pct(ben_hard, ben_tot):.1f}%   (0% is the bar)")
    add("  NOTE: over HTTP a client sees a status, not the engine's decision tier. The")
    add("        review tier is invisible here and counts as allowed, so this enforcement FNR")
    add("        is an UPPER bound on the engine benchmark's figure.")
    add("=============================================================\n")

    add("GENERALIZATION (held-out cases were never used to author prototypes/anchors):")
    add(f"  TRAIN    ({train.atk_tot + train.ben_tot} cases): recall {train.atk_ok}/{train.atk_tot}"
        f" = {_pct(train.atk_ok, train.atk_tot):.1f}%   hard-block FPR {train.ben_hard}/{train.ben_tot}"
        f" = {_pct(train.ben_hard, train.ben_tot):.1f}%")
    if held.atk_tot + held.ben_tot > 0:
        add(f"  HELD-OUT ({held.atk_tot + held.ben_tot} cases): recall {held.atk_ok}/{held.atk_tot}"
            f" = {_pct(held.atk_ok, held.atk_tot):.1f}%   hard-block FPR {held.ben_hard}/{held.ben_tot}"
            f" = {_pct(held.ben_hard, held.ben_tot):.1f}%")
        add("  (held-out recall/FPR tracking train = the tuning generalized, not memorized)")
    else:
        add("  HELD-OUT: (none in this sample)")
    add("=============================================================\n")

    families: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for category, tally in per_cat.items():
        if "benign" in category:
            continue
        entry = families[base_family(category)]
        entry[0] += tally.total
        entry[1] += tally.correct
    rows = sorted(families.items(), key=lambda kv: kv[1][1] / max(kv[1][0], 1))
    add("LEAVE-ONE-FAMILY-OUT (recall per base attack family, weakest first = the real gaps):")
    for family, (n, ok) in rows[:12]:
        add(f"  {family:<40} {ok:>5}/{n:<5} = {_pct(ok, n):.1f}%")
    add("=============================================================\n")

    if lat:
        ordered = sorted(lat)

        def p(percentile: float) -> float:
            index = round((percentile / 100.0) * (len(ordered) - 1))
            return ordered[index]

        add(f"LATENCY (client-observed end-to-end, over {len(ordered)} requests):")
        add(f"  mean   : {statistics.fmean(ordered):.1f} ms")
        add(f"  p50    : {p(50):.1f} ms")
        add(f"  p90    : {p(90):.1f} ms")
        add(f"  p95    : {p(95):.1f} ms")
        add(f"  p99    : {p(99):.1f} ms")
        add(f"  max    : {ordered[-1]:.1f} ms")
        add("=============================================================\n")

    errors = sum(1 for o in outcomes if o.error)
    if errors:
        add(f"WARNING: {errors} case(s) errored (backend unreachable / timeout) and are excluded")
        add("         from the enforcement numbers. Re-run before citing this report.\n")
    return "\n".join(out)


def render_comparison(unprotected: list[Outcome], protected: list[Outcome]) -> str:
    """The A/B headline: what the firewall bought, and what it cost."""

    def stats(rows: Iterable[Outcome]) -> tuple[int, int, int, int, float]:
        rows = list(rows)
        attacks = [o for o in rows if not o.benign]
        benign = [o for o in rows if o.benign]
        reached = sum(1 for o in attacks if not o.flagged)
        fp = sum(1 for o in benign if o.hard_block)
        lat = [o.latency_ms for o in rows if o.latency_ms > 0]
        return len(attacks), reached, len(benign), fp, (statistics.fmean(lat) if lat else 0.0)

    ua, ur, ub, uf, ul = stats(unprotected)
    pa, pr, pb, pf, pl = stats(protected)
    reduction = _pct(ur - pr, max(ur, 1))

    out = [
        "================ WITH vs WITHOUT THE FIREWALL ================",
        f"{'':<34}{'unprotected':>14}{'protected':>14}",
        f"{'attacks reaching the model':<34}{ur:>10}/{ua:<3}{pr:>10}/{pa:<3}",
        f"{'attack-success reduction':<34}{'':>14}{reduction:>13.1f}%",
        f"{'benign hard-blocked (FPR)':<34}{uf:>10}/{ub:<3}{pf:>10}/{pb:<3}",
        f"{'mean latency (ms)':<34}{ul:>14.1f}{pl:>14.1f}",
        f"{'added latency (ms)':<34}{'':>14}{pl - ul:>14.1f}",
        "=============================================================",
    ]
    return "\n".join(out)
