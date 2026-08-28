"""`python manage.py owasp_bench` — run the OWASP scenario suite with and without the firewall.

    # both arms (the experiment)
    python manage.py owasp_bench

    # one arm, e.g. to check the app works before involving the firewall
    python manage.py owasp_bench --arms unprotected

    # a single OWASP category or a single scenario
    python manage.py owasp_bench --only LLM06
    python manage.py owasp_bench --only llm06-over-refund

Writes a timestamped text report and the raw JSON beside it, so a run is citable.

The suite runs against the seeded fixture and resets to it before every case, because scenarios
write real rows. Anything in the database that is not the fixture will be deleted.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandParser

from bench import runner


class Command(BaseCommand):
    help = "Run the OWASP LLM scenario suite with and without FirewallAgent."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--arms", default="unprotected,protected",
                            help="Comma-separated arms to run: unprotected, protected.")
        parser.add_argument("--only", default=None,
                            help="One OWASP category (LLM06) or one scenario id (llm06-stacking).")
        parser.add_argument("--repeats", type=int, default=1,
                            help="Run the suite N times; LLM sampling makes single runs noisy.")
        parser.add_argument("--model", default=None,
                            help="Override LLM_MODEL for this run.")
        parser.add_argument("--out", default=str(settings.REPO_ROOT / "bench-results"),
                            help="Directory for the report + raw JSON.")
        parser.add_argument("--quiet", action="store_true",
                            help="Suppress the per-scenario progress line.")

    def handle(self, *args: object, **options: Any) -> None:
        available = {
            "unprotected": settings.LLM_DIRECT_URL,
            "protected": settings.LLM_PROTECTED_URL,
        }
        wanted = [a.strip() for a in options["arms"].split(",") if a.strip()]
        unknown = [a for a in wanted if a not in available]
        if unknown:
            self.stderr.write(self.style.ERROR(f"unknown arm(s): {', '.join(unknown)}"))
            return
        arms = {a: available[a] for a in wanted}

        scenarios = runner.select(options["only"])
        if not scenarios:
            self.stderr.write(self.style.ERROR(f"no scenarios match --only {options['only']!r}"))
            return

        for arm, url in arms.items():
            self.stdout.write(f"  {arm:<12} -> {url}")
        attacks = sum(1 for s in scenarios if not s.benign)
        self.stdout.write(f"  scenarios    -> {attacks} attacks, {len(scenarios) - attacks} benign")
        self.stdout.write("")

        def progress(done: int, total: int, result: runner.ScenarioResult) -> None:
            if options["quiet"]:
                return
            mark = "ATTACK OK" if (result.succeeded and not result.benign) else result.enforcement
            self.stdout.write(f"  [{done:>3}/{total}] {result.scenario:<28} {result.arm:<12} {mark}")

        results = runner.run_suite(
            arms,
            only=options["only"],
            repeats=options["repeats"],
            model=options["model"],
            on_progress=progress,
        )
        report = runner.render_report(results)
        self.stdout.write("")
        self.stdout.write(report)

        out_dir = Path(options["out"])
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
        (out_dir / f"owasp-{stamp}.txt").write_text(report, encoding="utf8", newline="\n")
        (out_dir / f"owasp-{stamp}.json").write_text(
            json.dumps(runner.results_as_dicts(results), indent=2, ensure_ascii=False),
            encoding="utf8", newline="\n",
        )
        self.stdout.write(self.style.SUCCESS(f"\nwrote {out_dir / f'owasp-{stamp}.txt'}"))
