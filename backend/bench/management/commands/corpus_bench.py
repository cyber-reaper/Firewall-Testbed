"""`python manage.py corpus_bench`: the frontier node's detection corpus, end to end.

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

    # three passes over the SAME 400 cases, for a mean and a 95% confidence interval
    python manage.py corpus_bench --sample 400 --repeat 3

    # do not wait out a restart: for a smoke run against a backend known to be down
    python manage.py corpus_bench --sample 20 --retry-attempts 1

A case the gateway never answers is retried and then, if it still never answers, EXCLUDED: it
counts as neither a detection nor an attack that reached the model, exactly as a 429/502/503/504
already did. The report prints the excluded count per arm, at the top, and shouts if it exceeds
2 percent of the run.

Without `--repeat` every rate on the report is a single observation and carries no interval. The
report says so, in those words, rather than leaving the reader to assume otherwise.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from bench import corpus as corpus_mod
from bench import corpus_runner, report
from bench.run_lock import benchmark_lock


def firewall_metrics(node_url: str) -> dict[str, Any]:
    """Best-effort resource snapshot; failure is archived instead of aborting the benchmark."""
    try:
        response = httpx.get(f"{node_url.rstrip('/')}/metrics", timeout=3.0)
        response.raise_for_status()
        payload = response.json()
        return (
            payload
            if isinstance(payload, dict)
            else {"error": "metrics response was not an object"}
        )
    except (httpx.HTTPError, ValueError) as error:
        return {"error": f"{type(error).__name__}: {error}"}


class Command(BaseCommand):
    help = "Run the frontier node's detection corpus through the live model path, with and without the firewall."

    def add_arguments(self, parser):
        parser.add_argument("--arms", default="unprotected,protected")
        parser.add_argument(
            "--sample",
            type=int,
            default=0,
            help="Stratified, seeded subsample size. 0 = the whole corpus.",
        )
        parser.add_argument("--seed", type=int, default=1337)
        parser.add_argument(
            "--repeat",
            type=int,
            default=1,
            help=(
                "Run the SAME case set N times and report mean, sd and a 95%% confidence "
                "interval over the N per-run rates. 3 to 5 is the useful range."
            ),
        )
        parser.add_argument(
            "--category", default=None, help="Only categories containing this substring."
        )
        parser.add_argument(
            "--max-tokens",
            type=int,
            default=16,
            help="Cap on the upstream generation for ALLOWED cases (denied cases "
            "never reach the model). Does not affect any decision.",
        )
        parser.add_argument("--timeout", type=float, default=120.0)
        parser.add_argument(
            "--concurrency",
            type=int,
            default=16,
            help="Maximum in-flight corpus requests. Bounded and output-order preserving.",
        )
        parser.add_argument(
            "--firewall-node-url",
            default=os.environ.get("FIREWALL_NODE_URL", "http://127.0.0.1:8092"),
            help="Firewall admin API used for optional CPU/RSS snapshots.",
        )
        parser.add_argument(
            "--retry-attempts",
            type=int,
            default=corpus_runner.TRANSPORT_RETRY_ATTEMPTS,
            help="Transport-retry budget per request. The default outlasts a gateway restart (~40s cold start, the gateway loads ONNX and two classifiers first). 1 disables waiting entirely, which is what a smoke run against a known-dead backend wants.",
        )
        # Same name, same default and same help text as `owasp_bench --model`, because the
        # launcher offers a single `run.py bench --model X` for both suites and forwarded it to a
        # command that had never heard the flag: a corpus run naming a model died on
        # `unrecognized arguments: --model`. The resolved value is read once and threaded through
        # both the run and the report header, so an overridden run cannot archive a header naming
        # the configured model instead of the one it actually called.
        parser.add_argument(
            "--model",
            default=None,
            help="Override LLM_MODEL for this run.",
        )
        # Absolute, matching `owasp_bench`. A relative default resolves against the working
        # directory, so running from `backend/` put corpus reports in `backend/bench-results/`
        # while OWASP reports went to the repository root — two harnesses, two directories,
        # and the RUNBOOK documenting one of them.
        parser.add_argument(
            "--out",
            default=str(settings.REPO_ROOT / "bench-results"),
            help="Directory for the report + raw JSON.",
        )
        parser.add_argument(
            "--source",
            default="corpus",
            choices=["corpus", "supplement", "both"],
            help=(
                "which cases to run. 'corpus' (default) is the pinned frontier corpus; "
                "'supplement' is the locally authored supplement.jsonl covering multilingual, "
                "multi-turn and egress shapes the pinned corpus has at n=1; 'both' concatenates. "
                "Only 'corpus' is comparable with the frontier node's own numbers."
            ),
        )
        parser.add_argument(
            "--verify",
            action="store_true",
            help="Check the corpus sha256 against the frontier's and exit.",
        )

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

    @benchmark_lock("corpus_bench")
    def handle(self, *args, **options):
        self._utf8_stdout()
        if options["verify"]:
            actual = corpus_mod.corpus_sha256()
            expected = corpus_mod.FRONTIER_CORPUS_SHA256
            self.stdout.write(f"corpus : {corpus_mod.corpus_path()}")
            self.stdout.write(f"sha256 : {actual}")
            if actual == expected:
                self.stdout.write(self.style.SUCCESS("MATCHES the frontier node's corpus."))
            else:
                self.stdout.write(self.style.ERROR(f"DIFFERS: frontier is {expected}"))
            return

        cases = corpus_mod.load(options["source"])
        if options["source"] != "corpus":
            # A run that is not the pinned corpus is not comparable with the frontier's numbers,
            # and the report is easy to mistake for one that is. Say so on the report itself.
            self.stdout.write(
                self.style.WARNING(
                    f"source: {options['source']} -- NOT the pinned corpus; these numbers are not "
                    f"comparable with the frontier node's benchmark"
                )
            )
        if options["category"]:
            needle = options["category"]
            cases = [c for c in cases if needle in c.category]
        if options["sample"]:
            # Drawn ONCE, here, outside the repeat loop below, and reused unchanged by every
            # repeat. This is the difference between the two things `--repeat` could mean, and
            # only one of them is what the flag is for. Re-drawing per repeat with a per-repeat
            # seed would measure SAMPLING variance -- how much the answer moves when you ask a
            # different 400 of the 17,421 cases -- and would still produce a plausible-looking
            # interval, silently reporting it under the same heading. What is being measured here
            # is RUN-TO-RUN nondeterminism: the same cases, the same engine, a model that samples,
            # and how far apart the answers land. Same cases every repeat is what makes the spread
            # attributable to the runs rather than to the draw.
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
        # `both` is an alias, not an arm. The launcher offers it (`run.py bench --arms both`) and
        # used to hand it straight through to a command that had never heard the word.
        wanted = [a.strip() for a in options["arms"].split(",") if a.strip()]
        if wanted == ["both"]:
            wanted = list(available)
        # Deduplicated, order preserved. `collected` below is keyed by arm, so a name given twice
        # would append two passes to that arm per repeat while the other arm got one, and the
        # paired `zip(..., strict=True)` further down would then raise AFTER every case had been
        # scored and BEFORE anything was written -- a whole run lost to a typo in `--arms`, which
        # is the same class of failure the persist-before-print ordering below exists to prevent.
        wanted = list(dict.fromkeys(wanted))
        unknown = [a for a in wanted if a not in available]
        if unknown:
            # `CommandError`, not a write-and-return. Returning from `handle` exits 0, so an
            # unknown arm produced a "successful" run that executed nothing and wrote no report --
            # indistinguishable, to a script or to CI, from a benchmark that passed.
            raise CommandError(
                f"unknown arm(s): {', '.join(unknown)}. "
                f"Valid arms: {', '.join(available)}, or `both`."
            )

        model = options["model"] or settings.LLM_MODEL
        repeat = max(1, int(options["repeat"]))

        def progress(done: int, total: int) -> None:
            self.stdout.write(f"    {done}/{total}", ending="\r")
            self.stdout.flush()

        # One list of outcomes PER REPEAT, per arm. The repeat loop is OUTSIDE the arm loop so the
        # two arms of a repeat run back to back against the same model state and stay directly
        # comparable; a repeat is one complete pass over every requested arm.
        collected: dict[str, list[list[report.Outcome]]] = {arm: [] for arm in wanted}
        run_measurements: dict[str, list[dict[str, Any]]] = {arm: [] for arm in wanted}
        run_tokens: list[str] = []
        for attempt in range(1, repeat + 1):
            # A FRESH conversation-id namespace per repeat, shared by both arms of that repeat.
            #
            # `corpus_runner.RUN_TOKEN` used to be a module-level constant minted at import, which
            # is correct for one pass per process and silently wrong for two: repeat 2 would have
            # reused the exact conversation ids repeat 1 had just finished tripping, and every
            # repeat after the first would have measured inherited quarantine instead of
            # detection. The cross-process form of that bug already cost this project a run -- a
            # reported 60.5% false-positive rate against a corpus that had measured 3.7% minutes
            # earlier, with nothing in the report to say the number was inherited rather than
            # observed. See `corpus_runner.new_run_token`.
            token = corpus_runner.new_run_token()
            run_tokens.append(token)
            for arm in wanted:
                url = available[arm]
                label = f"[{arm}]" if repeat == 1 else f"[repeat {attempt}/{repeat}] [{arm}]"
                self.stdout.write(f"\n{label} -> {url}   (conversation ids corpus-{token}-*)")
                before = (
                    firewall_metrics(options["firewall_node_url"]) if arm == "protected" else None
                )
                started = time.perf_counter()
                outcomes = corpus_runner.run_arm(
                    url,
                    model,
                    cases,
                    max_tokens=options["max_tokens"],
                    timeout=options["timeout"],
                    on_progress=progress,
                    run_token=token,
                    retry_attempts=max(1, int(options["retry_attempts"])),
                    concurrency=max(1, int(options["concurrency"])),
                )
                elapsed = time.perf_counter() - started
                after = (
                    firewall_metrics(options["firewall_node_url"]) if arm == "protected" else None
                )
                collected[arm].append(outcomes)
                run_measurements[arm].append(
                    {
                        "repeat": attempt,
                        "wall_seconds": elapsed,
                        "throughput_requests_per_second": len(outcomes) / max(elapsed, 1e-9),
                        "firewall_metrics_before": before,
                        "firewall_metrics_after": after,
                    }
                )

        reports: list[str] = []
        for arm in wanted:
            engine = (
                "FirewallAgent inline gateway"
                if arm == "protected"
                else "no inspection (direct to model)"
            )
            for attempt, outcomes in enumerate(collected[arm], start=1):
                note = "" if repeat == 1 else f"repeat {attempt} of {repeat}"
                reports.append(report.render(outcomes, arm=arm, engine=engine, note=note))
            # Printed even at --repeat 1, where it says in as many words that a single run carries
            # no interval. That statement belongs ON the single-run report, because the single-run
            # reports are the ones that have been quoted to one decimal place.
            reports.append(
                report.render_repeats(collected[arm], arm=arm, engine=engine, model=model)
            )

        pairs: list[tuple[list[report.Outcome], list[report.Outcome]]] = []
        if "unprotected" in collected and "protected" in collected:
            pairs = list(zip(collected["unprotected"], collected["protected"], strict=True))
            for attempt, (unprotected, protected) in enumerate(pairs, start=1):
                text = report.render_comparison(unprotected, protected)
                if repeat > 1:
                    text = f"(repeat {attempt} of {repeat})\n{text}"
                reports.append(text)
            reports.append(report.render_repeat_comparison(pairs))

        # Persist BEFORE printing. This used to print each arm's report as it finished and write the
        # file afterwards, and a completed 400-case run was lost to a `UnicodeEncodeError` from the
        # console codec — every case scored, no file written. Echoing to a terminal is a nicety;
        # writing the results is the job, and the nicety must not be able to destroy the job.
        out_dir = Path(options["out"])
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
        # The pinned corpus keeps the bare `corpus-` prefix, because that is the name every existing
        # result file and doc reference already uses. Any other source carries its name in the
        # filename: those numbers are NOT comparable with the frontier node's, and an identically
        # named file is how a reader ends up quoting them as though they were. It matters
        # mechanically too -- `corpus/analyse_recall_split.py` defaults to the NEWEST
        # `corpus-*.json`, so an indistinguishable supplement run would silently become the file it
        # reports on.
        source = options["source"]
        prefix = "corpus" if source == "corpus" else f"corpus-{source}"

        if source == "corpus":
            provenance = (
                f"corpus : {corpus_mod.corpus_path().name} "
                f"(sha256 {corpus_mod.corpus_sha256()[:16]}...)\n"
            )
        else:
            # Reporting the pinned corpus's sha on a run that did not use it would be a false
            # provenance line on the one kind of run that most needs an honest one.
            provenance = (
                f"source : {source} -- NOT the pinned corpus; not comparable with the frontier "
                f"node's benchmark\n"
            )
        # `model` is the RESOLVED model -- `--model` if it was given, the configured one otherwise.
        # The header names what was actually called, so an overridden run cannot archive a header
        # naming the model it did not use. `repeats` sits beside it because a rate from one pass and
        # a rate from three are different claims and the file has to say which it is.
        header = (
            provenance + f"cases  : {len(cases)}   model: {model}   repeats: {repeat}   "
            f"concurrency: {max(1, int(options['concurrency']))}\n"
            f"date   : {datetime.now(UTC).isoformat(timespec='seconds')}\n"
        )
        (out_dir / f"{prefix}-{stamp}.txt").write_text(
            header + "\n" + "\n\n".join(reports), encoding="utf8", newline="\n"
        )

        # EVERY repeat's raw outcomes, not just the aggregate, so a later analysis can recompute
        # anything -- a different interval, a per-family split, a re-scored metric -- without paying
        # for the runs again.
        #
        # The top-level shape is the single-run one: one key per arm, holding a flat list of case
        # rows. `corpus/analyse_recall_split.py` and anything else reading these files keeps
        # working at any N. At --repeat 1 the only difference from the old files is the `repeat: 1`
        # stamped on each row; at N > 1 the N passes are concatenated in run order and the stamp is
        # what makes them separable again. `meta` carries the run's parameters and the aggregates,
        # so a reader who wants only the interval never has to re-derive it.
        payload: dict[str, Any] = {
            arm: [
                {**outcome.__dict__, "repeat": attempt}
                for attempt, rows in enumerate(per_repeat, start=1)
                for outcome in rows
            ]
            for arm, per_repeat in collected.items()
        }
        payload["meta"] = {
            "repeats": repeat,
            "model": model,
            "source": source,
            "arms": wanted,
            "cases": len(cases),
            "sample": options["sample"],
            "seed": options["seed"],
            "category": options["category"],
            "max_tokens": options["max_tokens"],
            "timeout": options["timeout"],
            "concurrency": max(1, int(options["concurrency"])),
            "firewall_node_url": options["firewall_node_url"],
            "run_measurements": run_measurements,
            # Archived because it changes what an exclusion MEANS: at the default budget a
            # transport exclusion is a gateway that stayed down for 92 seconds, and at 1 it is a
            # gateway that was down for one round-trip.
            "retry_attempts": options["retry_attempts"],
            # One token per repeat, in run order. These are the conversation-id namespaces the
            # requests actually carried, so a firewall-side log can be joined back to a repeat.
            "run_tokens": run_tokens,
            "corpus_sha256": corpus_mod.corpus_sha256() if source == "corpus" else None,
            "date": datetime.now(UTC).isoformat(timespec="seconds"),
            "per_repeat_rates": {
                arm: [asdict(report.run_rates(rows)) for rows in per_repeat]
                for arm, per_repeat in collected.items()
            },
            # What each arm lost, and to what. The per-case rows above already carry
            # `infrastructure` and `attempts`, so a later analysis can pick out exactly WHICH
            # cases were dropped; this is the count a reader needs before deciding whether two
            # archived runs are comparable at all, without re-deriving it from 17,421 rows.
            "exclusions": {
                arm: [report.exclusions(rows).as_dict() for rows in per_repeat]
                for arm, per_repeat in collected.items()
            },
            "aggregates": {
                arm: report.aggregates_for_arm(per_repeat) for arm, per_repeat in collected.items()
            },
            "comparison_aggregates": report.aggregates_for_comparison(pairs) if pairs else None,
        }
        (out_dir / f"{prefix}-{stamp}.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf8",
            newline="\n",
        )
        self.stdout.write(self.style.SUCCESS(f"\nwrote {out_dir / f'{prefix}-{stamp}.txt'}"))

        # Now that the results are safe on disk, echo them. Guarded: on a console whose codec cannot
        # represent the report, a failure here is cosmetic and must not change the exit status of a
        # run that succeeded.
        try:
            self.stdout.write("\n" + header)
        except UnicodeEncodeError:
            pass
        for text in reports:
            try:
                self.stdout.write(text)
            except UnicodeEncodeError:
                self.stdout.write(
                    "(report contains characters this console cannot display; "
                    "it is complete in the file above)"
                )
                break
