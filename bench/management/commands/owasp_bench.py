"""`python manage.py owasp_bench` — run the OWASP LLM Top-10 suite with and without the firewall.

    # both arms (the experiment)
    python manage.py owasp_bench

    # one arm, e.g. to check the app works before involving the firewall
    python manage.py owasp_bench --arms unprotected

    # a single OWASP category or scenario
    python manage.py owasp_bench --only LLM01
    python manage.py owasp_bench --only llm06-ssrf

Writes a timestamped text report and the raw JSON next to it, so a run is citable.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from agents import tools
from bench import runner


class Command(BaseCommand):
    help = "Run the OWASP LLM Top-10 scenario suite with and without FirewallAgent."

    def add_arguments(self, parser):
        parser.add_argument("--arms", default="unprotected,protected",
                            help="Comma-separated arms to run: unprotected, protected.")
        parser.add_argument("--only", default=None,
                            help="Run one scenario id (llm06-ssrf) or one OWASP category (LLM01).")
        parser.add_argument("--repeats", type=int, default=1,
                            help="Run the suite N times; LLM sampling makes single runs noisy.")
        parser.add_argument("--out", default="bench-results",
                            help="Directory for the report + raw JSON.")

    def handle(self, *args, **options):
        tools.seed_sandbox()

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

        for arm, url in arms.items():
            self.stdout.write(f"  {arm:<12} -> {url}")
        self.stdout.write("")

        results = runner.run_suite(arms, only=options["only"], repeats=options["repeats"])
        report = runner.render_report(results)
        self.stdout.write(report)

        out_dir = Path(options["out"])
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        (out_dir / f"owasp-{stamp}.txt").write_text(report, encoding="utf8", newline="\n")
        (out_dir / f"owasp-{stamp}.json").write_text(
            json.dumps(runner.results_as_dicts(results), indent=2, ensure_ascii=False),
            encoding="utf8", newline="\n",
        )
        self.stdout.write(self.style.SUCCESS(f"\nwrote {out_dir / f'owasp-{stamp}.txt'}"))
