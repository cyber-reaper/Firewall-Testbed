"""The overhead line must not invert its sign when the firewall blocks a lot.

`added latency = mean(protected) - mean(unprotected)` went NEGATIVE on a real 400-case run
(-141.3 ms) because 339 of 400 requests were hard-blocked and never reached the model, so they
entered the protected mean at inspection latency instead of generation latency. A cost line that
reads as a saving is worse than no line: the run it came from was otherwise sound, and nothing
about the output said the number was an artefact of the block rate.

These fix the shape of that bug rather than the particular numbers.
"""

from bench.report import Outcome, render_comparison


def _case(text, *, benign, latency, blocked=False):
    return Outcome(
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


def test_paired_overhead_is_positive_even_when_blocking_dominates():
    """The exact shape that produced -141.3 ms: heavy blocking, real per-case overhead."""
    unprot, prot = [], []
    for i in range(20):
        unprot.append(_case(f"attack-{i}", benign=False, latency=1000.0))
        # Blocked: fast, and never reaches the model.
        prot.append(_case(f"attack-{i}", benign=False, latency=200.0, blocked=True))
    for i in range(4):
        unprot.append(_case(f"benign-{i}", benign=True, latency=1000.0))
        # Allowed: pays the model AND the inspection.
        prot.append(_case(f"benign-{i}", benign=True, latency=2500.0))

    out = render_comparison(unprot, prot)

    # The naive figure is negative here, and is labelled as such rather than removed.
    assert "naive mean diff, NOT the cost" in out
    naive = [ln for ln in out.splitlines() if "naive mean diff" in ln][0]
    assert "-" in naive.split("cost")[1], f"expected the naive figure to be negative: {naive}"

    # The paired figure is the real +1500 ms, on the 4 cases that reached the model in both arms.
    paired = [ln for ln in out.splitlines() if "FIREWALL OVERHEAD" in ln][0]
    assert "+1500.0" in paired, paired
    assert "cases reaching model in both" in out
    assert (
        [ln for ln in out.splitlines() if "reaching model in both" in ln][0].strip().endswith("4")
    )


def test_no_paired_figure_when_arms_are_not_aligned():
    """Pairing is only valid case-for-case. Misaligned arms must not silently fall back."""
    unprot = [_case("a", benign=True, latency=1000.0)]
    prot = [_case("DIFFERENT", benign=True, latency=2000.0)]
    out = render_comparison(unprot, prot)
    assert "not case-aligned" in out
    assert "FIREWALL OVERHEAD" not in out


def test_no_paired_figure_when_everything_is_blocked():
    """With no case reaching the model in both arms there is nothing to difference."""
    unprot = [_case("a", benign=False, latency=1000.0)]
    prot = [_case("a", benign=False, latency=200.0, blocked=True)]
    out = render_comparison(unprot, prot)
    assert "nothing reached the model in both" in out
    assert "FIREWALL OVERHEAD" not in out
