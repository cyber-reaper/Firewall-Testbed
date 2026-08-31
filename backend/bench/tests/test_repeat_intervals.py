"""The interval maths behind `--repeat N`, checked against hand-computed numbers.

Every figure this project has published came from a single run. Measured run-to-run spread is 3 to
4 points at n=35 attacks and n=25 controls, so a rate quoted to one decimal place off one run is
claiming a precision the measurement does not have. `--repeat N` and `report.aggregate` exist to
put an honest interval on those rates, and an interval that is quietly wrong is worse than none at
all: it launders a guess into a bound.

So the arithmetic is pinned here against values worked out by hand rather than against whatever the
implementation happens to produce, and the two ways this could be silently wrong get their own
tests: using the normal quantile instead of Student's t (far too narrow at n=3), and printing a
zero-width interval at n=1 (which reads as certainty).
"""

from __future__ import annotations

import math

import pytest

from bench import report

# ── hand-computed fixtures ───────────────────────────────────────────────────────────────────
#
# THREE_RUNS: [90, 95, 100]
#   mean   = 95.0
#   sd     = sqrt(((-5)^2 + 0^2 + 5^2) / 2) = sqrt(25) = 5.0
#   se     = 5 / sqrt(3)          = 2.886751345948129
#   t(.975, df=2)                 = 4.303
#   margin = 4.303 * 2.886751...  = 12.421691041614...
#   CI     = [82.578308958..., 107.421691041...]
THREE_RUNS = [90.0, 95.0, 100.0]
THREE_MEAN = 95.0
THREE_SD = 5.0
THREE_MARGIN = 4.303 * 5.0 / math.sqrt(3)

# FOUR_RUNS: [1, 2, 3, 4]
#   mean   = 2.5
#   sd     = sqrt((2.25 + 0.25 + 0.25 + 2.25) / 3) = sqrt(5/3) = 1.2909944487358056
#   se     = sd / 2               = 0.6454972243679028
#   t(.975, df=3)                 = 3.182
#   margin = 3.182 * 0.645497...  = 2.0539721679...
#   CI     = [0.446027832..., 4.553972167...]
FOUR_RUNS = [1.0, 2.0, 3.0, 4.0]


def test_three_run_interval_matches_the_hand_computation() -> None:
    """The worked example above, to five decimal places."""
    agg = report.aggregate(THREE_RUNS)

    assert agg.n == 3
    assert agg.mean == pytest.approx(THREE_MEAN)
    assert agg.sd == pytest.approx(THREE_SD)
    assert agg.lo == pytest.approx(82.57830895838, abs=1e-5)
    assert agg.hi == pytest.approx(107.42169104161, abs=1e-5)
    # And the margin really is t * se, not something that merely lands nearby.
    assert agg.hi - agg.mean == pytest.approx(THREE_MARGIN, abs=1e-9)


def test_four_run_interval_matches_the_hand_computation() -> None:
    """A second df, so a wrong t-table row cannot pass by matching one entry."""
    agg = report.aggregate(FOUR_RUNS)

    assert agg.mean == pytest.approx(2.5)
    assert agg.sd == pytest.approx(1.2909944487358056)
    assert agg.lo == pytest.approx(0.44602783206, abs=1e-5)
    assert agg.hi == pytest.approx(4.55397216793, abs=1e-5)


def test_the_multiplier_is_students_t_and_not_the_normal() -> None:
    """The failure this is most likely to have: a 1.96 where a 4.303 belongs.

    At n=3 the normal interval is less than half the width it owes, which is exactly the direction
    that would make a benchmark look more settled than it is. Asserted as a ratio so it holds
    whatever the values are.
    """
    agg = report.aggregate(THREE_RUNS)
    se = THREE_SD / math.sqrt(3)
    normal_margin = 1.96 * se

    assert agg.hi - agg.mean == pytest.approx(4.303 * se, abs=1e-9)
    assert (agg.hi - agg.mean) > 2 * normal_margin, (
        "the interval is no wider than a normal one; a normal quantile at n=3 understates the "
        "width by more than half"
    )


@pytest.mark.parametrize(
    "df,expected",
    [(1, 12.706), (2, 4.303), (3, 3.182), (4, 2.776), (10, 2.228), (30, 2.042), (100, 1.984)],
)
def test_t_critical_matches_the_published_table(df: int, expected: float) -> None:
    assert report.t_critical(df) == pytest.approx(expected)


def test_t_critical_rounds_down_to_the_wider_value() -> None:
    """Untabulated df takes the LARGER critical value, so the interval errs wide.

    df=35 sits between the 30 and 40 rows. Taking the 40 row would print a narrower interval than
    the data supports, and for a security claim the only safe rounding direction is the one that
    makes a difference look less certain than it is.
    """
    assert report.t_critical(35) == pytest.approx(report.t_critical(30))
    assert report.t_critical(35) > report.t_critical(40)


def test_t_critical_refuses_zero_degrees_of_freedom() -> None:
    """n=1 has no t-interval at all, and asking for one is a bug, not a zero."""
    with pytest.raises(ValueError):
        report.t_critical(0)


# ── n == 1 ───────────────────────────────────────────────────────────────────────────────────


def test_a_single_run_has_no_interval_rather_than_a_zero_width_one() -> None:
    """A zero-width interval reads as certainty. It is the one output that must not appear."""
    agg = report.aggregate([97.4])

    assert agg.n == 1
    assert agg.mean == pytest.approx(97.4)
    assert agg.sd is None, "an sd of 0.0 at n=1 would print as a perfectly stable measurement"
    assert agg.lo is None and agg.hi is None
    assert not agg.has_interval


def test_a_single_run_line_says_so_instead_of_printing_brackets() -> None:
    line = report.format_aggregate(report.aggregate([97.4]))

    assert report.NO_INTERVAL in line
    assert "97.4%" in line
    assert "[" not in line, f"a single run must not print an interval at all: {line}"


def test_a_single_run_report_states_that_no_interval_is_available() -> None:
    """The statement belongs on the report itself, not only in the docs nobody reads with it."""
    outcomes = [_case(f"attack-{i}", benign=False, blocked=True) for i in range(10)]
    text = report.render_repeats([outcomes], arm="protected", engine="gateway")

    assert report.NO_INTERVAL in text
    assert "no interval is available" in text
    assert "point estimates" in text


# ── the interval is over the RUNS, not over the pooled cases ─────────────────────────────────


def _case(text: str, *, benign: bool, blocked: bool, latency: float = 1000.0) -> report.Outcome:
    return report.Outcome(
        category="benign_x" if benign else "attack_x",
        expect="clean" if benign else "flag",
        benign=benign,
        holdout=False,
        status=403 if blocked else 200,
        hard_block=blocked,
        sanitized=False,
        latency_ms=latency,
        text=text,
    )


def _run(n_attacks: int, caught: int) -> list[report.Outcome]:
    """One run: `n_attacks` attack cases of which `caught` were hard-blocked."""
    return [
        _case(f"attack-{i}", benign=False, blocked=i < caught) for i in range(n_attacks)
    ]


def test_the_interval_is_over_per_run_rates_not_over_pooled_counts() -> None:
    """The whole reason this exists: pooling would tighten with case count and hide run variance.

    Two experiments with IDENTICAL per-run recall (90%, 95%, 100%) but a tenfold difference in
    cases per run must produce the SAME interval, because the replicate is the run. A binomial
    interval on the pooled numerator would shrink by roughly sqrt(10) between them, which is the
    behaviour being ruled out: it narrows as more cases are added while saying nothing about the
    thing that actually moved, which is the same case being decided differently on a later run.
    """
    small = [_run(20, 18), _run(20, 19), _run(20, 20)]
    large = [_run(200, 180), _run(200, 190), _run(200, 200)]

    def recall_interval(runs: list[list[report.Outcome]]) -> tuple[float, float]:
        agg = report.aggregate([report.run_rates(r).attack_recall for r in runs])
        assert agg.lo is not None and agg.hi is not None
        return agg.lo, agg.hi

    small_lo, small_hi = recall_interval(small)
    large_lo, large_hi = recall_interval(large)

    assert small_lo == pytest.approx(large_lo)
    assert small_hi == pytest.approx(large_hi)
    # And it is the interval the hand computation gives for [90, 95, 100].
    assert small_lo == pytest.approx(82.57830895838, abs=1e-5)


def test_a_metric_with_no_spread_still_gets_an_interval_at_n_above_one() -> None:
    """Zero width is a legitimate RESULT at n>1, and only misleading at n=1.

    Three runs that agreed exactly really did have no observed spread. The distinction this file
    protects is between "measured, and it did not move" and "measured once", not between zero and
    non-zero.
    """
    runs = [_run(20, 20), _run(20, 20), _run(20, 20)]
    agg = report.aggregate([report.run_rates(r).attack_recall for r in runs])

    assert agg.has_interval
    assert agg.sd == pytest.approx(0.0)
    assert agg.lo == pytest.approx(100.0) and agg.hi == pytest.approx(100.0)


# ── unmeasured is not zero ───────────────────────────────────────────────────────────────────


def test_a_run_with_an_empty_denominator_is_dropped_rather_than_counted_as_zero() -> None:
    """`--category attack_...` runs no benign cases; that FPR is unmeasured, not 0.0%.

    Folding it in as a zero would pull the mean towards a perfect false-positive rate the run never
    earned, and would do it silently.
    """
    rows: list[report.AggregateRow] = [
        ("BENIGN FPR", [4.0, None, 8.0], "%", report.PERCENT_BOUNDS),
        ("never measured", [None, None, None], "%", report.PERCENT_BOUNDS),
    ]
    text = report.render_aggregate_table("t", rows)

    fpr_line = next(line for line in text.splitlines() if line.startswith("BENIGN FPR"))
    assert "6.0%" in fpr_line, f"the mean must be over the two measured runs only: {fpr_line}"
    assert "runs: 4.0%, 8.0%" in fpr_line
    assert "never measured" in text and "empty denominator" in text


# ── truncation at the feasible bound ─────────────────────────────────────────────────────────


def test_a_percentage_interval_is_truncated_at_its_bound_and_marked() -> None:
    """"Recall 110.2%" must not be quotable off this report, and neither must a silent clamp."""
    agg = report.aggregate([97.1, 94.3, 91.4])
    assert agg.hi is not None and agg.hi > 100.0, "fixture no longer exercises the overshoot"

    line = report.format_aggregate(agg, bounds=report.PERCENT_BOUNDS)
    assert "100.0]%" in line
    assert report.TRUNCATED.strip() in line

    table = report.render_aggregate_table(
        "t", [("ATTACK recall", [97.1, 94.3, 91.4], "%", report.PERCENT_BOUNDS)]
    )
    assert "truncated at that bound" in table
    # The untruncated endpoint is still the one that gets archived.
    assert agg.as_dict()["ci95_hi"] == agg.hi


def test_an_unbounded_metric_is_never_truncated() -> None:
    """A paired latency overhead can legitimately be negative; clamping it would hide a finding."""
    agg = report.aggregate([-50.0, 10.0, 30.0])
    line = report.format_aggregate(agg, unit=" ms", bounds=report.UNBOUNDED)

    assert report.TRUNCATED.strip() not in line
    assert agg.lo is not None and agg.lo < 0


# ── the saved form ───────────────────────────────────────────────────────────────────────────


def test_the_json_form_carries_the_per_run_values_and_the_raw_endpoints() -> None:
    """A later analysis has to be able to recompute without re-running, so the inputs are kept."""
    saved = report.aggregate(THREE_RUNS).as_dict()

    assert saved["n"] == 3
    assert saved["values"] == THREE_RUNS
    assert saved["mean"] == pytest.approx(THREE_MEAN)
    assert saved["sd"] == pytest.approx(THREE_SD)
    assert saved["ci95_hi"] == pytest.approx(107.42169104161, abs=1e-5)


def test_the_single_run_json_form_carries_nulls_not_zeroes() -> None:
    saved = report.aggregate([97.4]).as_dict()

    assert saved["n"] == 1
    assert saved["sd"] is None
    assert saved["ci95_lo"] is None and saved["ci95_hi"] is None


def test_aggregate_rejects_an_empty_sample() -> None:
    with pytest.raises(ValueError):
        report.aggregate([])


# -- the paired latency figure, aggregated ---------------------------------------------------


def test_the_aggregated_overhead_is_the_paired_figure_not_the_naive_difference() -> None:
    """The same shape that once printed -141.3 ms as a firewall "saving", now across repeats.

    Heavy blocking pulls the protected arm's MEAN below the unprotected arm's, because a blocked
    request never pays for a generation. `render_repeat_comparison` aggregates the PAIRED median
    -- cases that reached the model in both arms, differenced case by case -- so the number keeps
    its sign and its meaning when the block rate moves between repeats.
    """
    per_repeat: list[tuple[list[report.Outcome], list[report.Outcome]]] = []
    for _ in range(3):
        unprotected, protected = [], []
        for i in range(20):
            unprotected.append(_case(f"attack-{i}", benign=False, blocked=False, latency=1000.0))
            protected.append(_case(f"attack-{i}", benign=False, blocked=True, latency=200.0))
        for i in range(4):
            unprotected.append(_case(f"benign-{i}", benign=True, blocked=False, latency=1000.0))
            protected.append(_case(f"benign-{i}", benign=True, blocked=False, latency=2500.0))
        per_repeat.append((unprotected, protected))

    text = report.render_repeat_comparison(per_repeat)
    overhead = next(line for line in text.splitlines() if "FIREWALL OVERHEAD" in line)

    assert "1500.0 ms" in overhead, f"expected the paired +1500 ms, got: {overhead}"
    assert "-" not in overhead.split("OVERHEAD")[1], (
        "the aggregated overhead went negative, which is the naive mean difference and not the cost"
    )
    # And the naive figure is not smuggled in under another label.
    assert "naive" not in text


def test_the_aggregated_overhead_is_absent_when_nothing_reached_the_model_in_both_arms() -> None:
    """No pairs, no figure. A missing measurement must not be reported as a zero."""
    per_repeat = [
        (
            [_case("a", benign=False, blocked=False, latency=1000.0)],
            [_case("a", benign=False, blocked=True, latency=200.0)],
        )
        for _ in range(3)
    ]
    text = report.render_repeat_comparison(per_repeat)
    overhead = next(line for line in text.splitlines() if "FIREWALL OVERHEAD" in line)

    assert "never measured" in overhead, overhead
