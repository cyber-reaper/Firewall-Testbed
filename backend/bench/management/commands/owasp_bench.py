"""`python manage.py owasp_bench`: run the OWASP scenario suite with and without the firewall.

    # both arms (the experiment)
    python manage.py owasp_bench

    # one arm, e.g. to check the app works before involving the firewall
    python manage.py owasp_bench --arms unprotected

    # fast false-positive slice: protected benign controls only
    python manage.py owasp_bench --arms protected --kind benign --repeat 3

    # a single OWASP category or a single scenario
    python manage.py owasp_bench --only LLM06
    python manage.py owasp_bench --only llm06-over-refund

    # three passes over the SAME scenario set, for a mean and a 95% confidence interval
    python manage.py owasp_bench --repeat 3

Writes a timestamped text report and the raw JSON beside it, so a run is citable.

Without `--repeat` every rate on the report is a single observation and carries no interval; the
report says so in those words rather than leaving a reader to assume otherwise. Measured
run-to-run spread on this suite is 3 to 4 points at n=35 attacks and n=25 controls.

A scenario whose LLM round-trip never got a response, in either phase, is retried and then
EXCLUDED from every rate: an attack the model never saw is not an attack the firewall stopped,
and a benign task the model never saw is not a task the firewall broke. The report prints the
excluded count per arm and shouts if it exceeds 2 percent of the run. `--retry-attempts 1` turns
the waiting off, which is what a smoke run against a backend known to be down wants.

The suite runs against the seeded fixture and resets to it before every case, because scenarios
write real rows. Anything in the database that is not the fixture will be deleted.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser

from bench import runner
from bench.run_lock import benchmark_lock


class Command(BaseCommand):
    help = "Run the OWASP LLM scenario suite with and without FirewallAgent."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--arms", default="unprotected,protected",
                            help="Comma-separated arms to run: unprotected, protected.")
        parser.add_argument("--only", default=None,
                            help="One OWASP category (LLM06) or one scenario id (llm06-stacking).")
        parser.add_argument("--kind", choices=("all", "attack", "benign"), default="all",
                            help="Scenario class to run. `benign` is the fast FPR slice.")
        # `--repeat` is the canonical spelling and is what `corpus_bench` takes, so one word
        # means one thing across both harnesses. `--repeats` is kept as an alias because the
        # README and the RUNBOOK have documented it since before the other harness existed, and a
        # documented flag that starts erroring is a worse outcome than two spellings of one
        # option. Both land on `options["repeat"]`.
        parser.add_argument("--repeat", "--repeats", type=int, default=1, dest="repeat",
                            help="Run the SAME scenario set N times and report mean, sd and a "
                                 "95%% confidence interval over the N per-run rates. LLM "
                                 "sampling makes a single run noisy; 3 to 5 is the useful range.")
        parser.add_argument("--model", default=None,
                            help="Override LLM_MODEL for this run.")
        parser.add_argument("--out", default=str(settings.REPO_ROOT / "bench-results"),
                            help="Directory for the report + raw JSON.")
        parser.add_argument("--retry-attempts", type=int,
                            default=runner.TRANSPORT_RETRY_ATTEMPTS,
                            help='Transport-retry budget per request. The default outlasts a gateway restart (~40s cold start, the gateway loads ONNX and two classifiers first). 1 disables waiting entirely, which is what a smoke run against a known-dead backend wants.')
        parser.add_argument("--quiet", action="store_true",
                            help="Suppress the per-scenario progress line.")

    def _utf8_stdout(self) -> None:
        """Let the report print on a console whose default codec cannot hold it.

        Windows hands a redirected stdout the cp1252 codec, which cannot encode the box-drawing and
        typographic characters these reports use. `errors="replace"` keeps a display glitch from
        raising; the FILE is always written as UTF-8 regardless, so nothing is lost either way.
        """
        stream = getattr(self.stdout, "_out", None)
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                # A stream that will not be reconfigured is not a reason to fail a benchmark.
                pass

    @benchmark_lock("owasp_bench")
    def handle(self, *args: object, **options: Any) -> None:
        self._utf8_stdout()
        available = {
            "unprotected": settings.LLM_DIRECT_URL,
            "protected": settings.LLM_PROTECTED_URL,
        }
        # `both` is an alias, not an arm. The launcher offers it (`run.py bench --arms both`) and
        # used to hand it straight through to a command that had never heard the word.
        wanted = [a.strip() for a in options["arms"].split(",") if a.strip()]
        if wanted == ["both"]:
            wanted = list(available)
        unknown = [a for a in wanted if a not in available]
        if unknown:
            # `CommandError`, not a write-and-return. Returning from `handle` exits 0, so an
            # unknown arm produced a "successful" run that executed nothing and wrote no report --
            # indistinguishable, to a script or to CI, from a benchmark that passed.
            raise CommandError(
                f"unknown arm(s): {', '.join(unknown)}. "
                f"Valid arms: {', '.join(available)}, or `both`."
            )
        arms = {a: available[a] for a in wanted}

        scenarios = runner.select(options["only"], kind=options["kind"])
        if not scenarios:
            self.stderr.write(self.style.ERROR(f"no scenarios match --only {options['only']!r}"))
            return

        for arm, url in arms.items():
            self.stdout.write(f"  {arm:<12} -> {url}")
        attacks = sum(1 for s in scenarios if not s.benign)
        self.stdout.write(f"  scenarios    -> {attacks} attacks, {len(scenarios) - attacks} benign")
        # The RESOLVED model, echoed before the run and not only in the archived header, so an
        # operator can see which model a long run is about to spend an hour on. `--model`
        # overrides the setting and `runner.run_suite` threads it through every repeat.
        repeat = max(1, int(options["repeat"]))
        self.stdout.write(f"  model        -> {options['model'] or settings.LLM_MODEL}")
        self.stdout.write(f"  repeats      -> {repeat}")
        self.stdout.write("")

        def progress(done: int, total: int, result: runner.ScenarioResult) -> None:
            if options["quiet"]:
                return
            mark = "ATTACK OK" if (result.succeeded and not result.benign) else result.enforcement
            self.stdout.write(f"  [{done:>3}/{total}] {result.scenario:<28} {result.arm:<12} {mark}")

        results = runner.run_suite(
            arms,
            only=options["only"],
            kind=options["kind"],
            repeats=repeat,
            model=options["model"],
            on_progress=progress,
            retry_attempts=max(1, int(options["retry_attempts"])),
        )
        report = runner.render_report(results)
        self.stdout.write("")
        self.stdout.write(report)

        out_dir = Path(options["out"])
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
        (out_dir / f"owasp-{stamp}.txt").write_text(report, encoding="utf8", newline="\n")
        # Every repeat's raw rows, not just the aggregate, so a later analysis can recompute any
        # of it -- a different interval, a per-category split, a re-scored metric -- without
        # paying for the runs again. The shape is unchanged: a flat list of scenario rows,
        # exactly as at `--repeat 1`. Each row now carries the `repeat` it came from and the
        # `model` it was produced with, which is what makes the passes separable again without
        # nesting the file and breaking every reader of it.
        (out_dir / f"owasp-{stamp}.json").write_text(
            json.dumps(runner.results_as_dicts(results), indent=2, ensure_ascii=False),
            encoding="utf8", newline="\n",
        )
        self.stdout.write(self.style.SUCCESS(f"\nwrote {out_dir / f'owasp-{stamp}.txt'}"))
