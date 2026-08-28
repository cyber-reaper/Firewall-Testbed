"""`python manage.py corpus_bench` — the frontier node's detection corpus, end to end.

Runs the same 17,421 labelled cases the frontier's `tests/detection_benchmark.rs` scores against,
but through the real HTTP path, with and without FirewallAgent in front of the model.

    # verify the corpus is the frontier's, byte for byte
    python manage.py corpus_bench --verify

    # a quick, stratified, reproducible run of both arms
    python manage.py corpus_bench --sample 400

    # the full corpus, protected arm only
    python manage.py corpus_bench --arms protected

    # one attack family
    python manage.py corpus_bench --category attack_data_exfiltration --sample 200
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from bench import corpus as corpus_mod
from bench import corpus_runner, report


class Command(BaseCommand):
    help = "Run the frontier node's detection corpus end-to-end, with and without the firewall."

    def add_arguments(self, parser):
        parser.add_argument("--arms", default="unprotected,protected")
        parser.add_argument("--sample", type=int, default=0,
                            help="Stratified, seeded subsample size. 0 = the whole corpus.")
        parser.add_argument("--seed", type=int, default=1337)
        parser.add_argument("--category", default=None,
                            help="Only categories containing this substring.")
        parser.add_argument("--max-tokens", type=int, default=16,
                            help="Cap on the upstream generation for ALLOWED cases (denied cases "
                                 "never reach the model). Does not affect any decision.")
        parser.add_argument("--timeout", type=float, default=120.0)
        parser.add_argument("--out", default="bench-results")
        parser.add_argument("--verify", action="store_true",
                            help="Check the corpus sha256 against the frontier's and exit.")

    def handle(self, *args, **options):
        if options["verify"]:
            actual = corpus_mod.corpus_sha256()
            expected = corpus_mod.FRONTIER_CORPUS_SHA256
            self.stdout.write(f"corpus : {corpus_mod.corpus_path()}")
            self.stdout.write(f"sha256 : {actual}")
            if actual == expected:
                self.stdout.write(self.style.SUCCESS("MATCHES the frontier node's corpus."))
            else:
                self.stdout.write(self.style.ERROR(f"DIFFERS - frontier is {expected}"))
            return

        cases = corpus_mod.load()
        if options["category"]:
            needle = options["category"]
            cases = [c for c in cases if needle in c.category]
        if options["sample"]:
            cases = corpus_mod.stratified_sample(cases, options["sample"], seed=options["seed"])

        attacks = sum(1 for c in cases if not c.benign)
        self.stdout.write(
            f"corpus: {len(cases)} cases  ({attacks} attack / {len(cases) - attacks} benign, "
            f"{sum(1 for c in cases if c.holdout)} held-out)"
        )

        available = {
            "unprotected": settings.LLM_DIRECT_URL,
            "protected": settings.LLM_PROTECTED_URL,
        }
        wanted = [a.strip() for a in options["arms"].split(",") if a.strip()]
        unknown = [a for a in wanted if a not in available]
        if unknown:
            self.stderr.write(self.style.ERROR(f"unknown arm(s): {', '.join(unknown)}"))
            return

        def progress(done: int, total: int) -> None:
            self.stdout.write(f"    {done}/{total}", ending="\r")
            self.stdout.flush()

        reports: list[str] = []
        collected: dict[str, list[report.Outcome]] = {}
        for arm in wanted:
            url = available[arm]
            self.stdout.write(f"\n[{arm}] -> {url}")
            outcomes = corpus_runner.run_arm(
                url, settings.LLM_MODEL, cases,
                max_tokens=options["max_tokens"], timeout=options["timeout"],
                on_progress=progress,
            )
            collected[arm] = outcomes
            engine = "FirewallAgent inline gateway" if arm == "protected" else "no inspection (direct to model)"
            text = report.render(outcomes, arm=arm, engine=engine)
            reports.append(text)
            self.stdout.write(text)

        if "unprotected" in collected and "protected" in collected:
            comparison = report.render_comparison(collected["unprotected"], collected["protected"])
            reports.append(comparison)
            self.stdout.write(comparison)

        out_dir = Path(options["out"])
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        header = (
            f"corpus : {corpus_mod.corpus_path().name} (sha256 {corpus_mod.corpus_sha256()[:16]}...)\n"
            f"cases  : {len(cases)}   model: {settings.LLM_MODEL}\n"
            f"date   : {datetime.now(timezone.utc).isoformat(timespec='seconds')}\n"
        )
        (out_dir / f"corpus-{stamp}.txt").write_text(
            header + "\n" + "\n\n".join(reports), encoding="utf8", newline="\n")
        (out_dir / f"corpus-{stamp}.json").write_text(
            json.dumps(
                {arm: [o.__dict__ for o in rows] for arm, rows in collected.items()},
                indent=2, ensure_ascii=False),
            encoding="utf8", newline="\n")
        self.stdout.write(self.style.SUCCESS(f"\nwrote {out_dir / f'corpus-{stamp}.txt'}"))
