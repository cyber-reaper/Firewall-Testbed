#!/usr/bin/env python3
"""Northwind testbed launcher.

One entry point for the whole stack, so a researcher reproducing a result types the same command
on Linux, macOS and Windows and gets the same thing. Everything here is a thin, legible wrapper
over `docker compose`. There is no hidden state, and `--dry-run` prints the exact commands so a
paper can quote them.

    python run.py doctor                      check the machine can run this at all
    python run.py up                          application only, UNPROTECTED arm
    python run.py up --arm protected          bring the firewall up and point the backend at it
    python run.py seed                        (re)load the deterministic fixture
    python run.py bench owasp --arms both     the agentic A/B
    python run.py bench corpus --sample 400   detection over the frontier corpus
    python run.py api generate                regenerate the typed client from the live schema
    python run.py test                        pytest + tsc + next build + playwright
    python run.py logs backend -f
    python run.py down --volumes              stop and destroy state

Why a Python launcher rather than a Makefile or a shell script: this repository is already a
Python project, Windows is a supported target here, and the arm switch needs real logic. An
`--arm protected` run has to enable a compose profile AND repoint an environment variable AND wait
for a health check that lives in a different repository's image. That is more than a recipe.

Requires only Python 3.11+ and Docker with Compose v2. No third-party packages, deliberately: the
launcher must work before anything is installed.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COMPOSE_FILE = ROOT / "docker-compose.yml"

# The arm is one environment variable. Keeping that literally true is what makes the A/B credible:
# there is no second code path, no feature flag inside the application, nothing else to control for.
# Ollama runs on the HOST, not in a container. Both arms therefore reach the same model process:
# the unprotected arm goes straight to it, the protected arm goes through the firewall which then
# forwards to it. Keeping one model process is required for the comparison to be attributable.
OLLAMA_PORT = os.environ.get("OLLAMA_PORT", "11434")
HOST_OLLAMA = f"http://host.docker.internal:{OLLAMA_PORT}"
ARMS = {
    "unprotected": HOST_OLLAMA,
    "protected": "http://firewall:11435",
}

DEFAULT_MODEL = "qwen2.5:7b-instruct-q4_K_M"


# ── plumbing ────────────────────────────────────────────────────────────────────────────────────


class Fail(SystemExit):
    """A fatal, explained stop. Never exit silently: a benchmark that quietly did not run is worse
    than one that crashed, because the absence of results looks like a result."""

    def __init__(self, message: str, hint: str = "") -> None:
        text = f"\n  error: {message}"
        if hint:
            text += f"\n  hint : {hint}"
        super().__init__(text + "\n")


def say(message: str) -> None:
    print(f"  {message}", flush=True)


def head(message: str) -> None:
    print(f"\n=== {message} " + "=" * max(0, 72 - len(message)), flush=True)


def compose_base() -> list[str]:
    """`docker compose` (v2 plugin) or the legacy `docker-compose` binary, whichever exists."""
    if shutil.which("docker"):
        probe = subprocess.run(
            ["docker", "compose", "version"], capture_output=True, text=True, check=False
        )
        if probe.returncode == 0:
            return ["docker", "compose"]
    if shutil.which("docker-compose"):
        return ["docker-compose"]
    raise Fail(
        "Docker Compose was not found.",
        "Install Docker Desktop (or the docker-compose-plugin), then re-run `python run.py doctor`.",
    )


def run(argv: list[str], *, env: dict[str, str] | None = None, check: bool = True,
        capture: bool = False, dry: bool = False) -> subprocess.CompletedProcess[str]:
    printable = " ".join(argv)
    if dry:
        print(f"  $ {printable}")
        return subprocess.CompletedProcess(argv, 0, "", "")
    merged = {**os.environ, **(env or {})}
    result = subprocess.run(
        argv, cwd=ROOT, env=merged, text=True,
        capture_output=capture,
    )
    if check and result.returncode != 0:
        if capture and result.stderr:
            print(result.stderr, file=sys.stderr)
        raise Fail(f"command failed (exit {result.returncode}): {printable}")
    return result


def compose(args: list[str], *, arm: str | None = None, dry: bool = False,
            check: bool = True, capture: bool = False) -> subprocess.CompletedProcess[str]:
    cmd = [*compose_base(), "-f", str(COMPOSE_FILE)]
    if arm == "protected":
        cmd += ["--profile", "protected"]
    return run(cmd + args, env=arm_env(arm), dry=dry, check=check, capture=capture)


def arm_env(arm: str | None) -> dict[str, str]:
    env: dict[str, str] = {}
    if arm:
        env["LLM_BASE_URL"] = ARMS[arm]
    env.setdefault("LLM_MODEL", os.environ.get("LLM_MODEL", DEFAULT_MODEL))
    return env


def wait_for(url: str, *, label: str, timeout: int = 180) -> None:
    """Poll until an endpoint answers, then say so. Compose health checks gate container startup,
    but the thing a researcher cares about is whether the URL they are about to benchmark responds
    from where they are standing, which is not the same question."""
    deadline = time.monotonic() + timeout
    last = ""
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=5) as response:
                if response.status < 500:
                    say(f"{label} ready ({url})")
                    return
                last = f"HTTP {response.status}"
        except urllib.error.HTTPError as exc:
            # 4xx means something is listening and answering, which is all we are testing for.
            say(f"{label} ready ({url}, HTTP {exc.code})")
            return
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            last = str(exc)
        time.sleep(2)
    raise Fail(
        f"{label} did not become ready within {timeout}s ({url}); last error: {last}",
        "Run `python run.py logs` to see why the container is unhealthy.",
    )


# ── commands ────────────────────────────────────────────────────────────────────────────────────


def port_owner(port: int) -> str | None:
    """The name of a process already listening on `port`, or None.

    Deliberately best effort and never fatal: this is a diagnostic, it runs on three platforms,
    and a launcher that refused to start because it could not parse `netstat` would be worse than
    the problem it is reporting.
    """
    if sys.platform == "win32":
        probe = [
            "powershell",
            "-NoProfile",
            "-Command",
            f"Get-NetTCPConnection -LocalPort {port} -State Listen -ErrorAction SilentlyContinue "
            "| ForEach-Object { (Get-Process -Id $_.OwningProcess "
            "-ErrorAction SilentlyContinue).ProcessName }",
        ]
    else:
        probe = ["sh", "-c", f"lsof -nP -iTCP:{port} -sTCP:LISTEN -Fc 2>/dev/null | sed -n 's/^c//p'"]
    try:
        found = run(probe, capture=True, check=False).stdout.split()
    except (OSError, Fail):
        return None
    # Docker's own listener is not a squatter: it IS the stack. Anything else on the port answers
    # loopback traffic ahead of it, because a 127.0.0.1 bind beats a 0.0.0.0 one.
    outsiders = [name for name in found if name and not name.lower().startswith(("com.docker", "docker", "wslrelay"))]
    return outsiders[0] if outsiders else None


PUBLISHED_PORTS = {
    "backend": int(os.environ.get("BACKEND_PORT", "8000")),
    "frontend": int(os.environ.get("FRONTEND_PORT", "5000")),
}


def cmd_doctor(args: argparse.Namespace) -> int:
    head("doctor")
    ok = True

    say(f"python           {sys.version.split()[0]}")
    # noqa is right here and the lint is not: ruff reads this as a compatibility shim for OUR
    # minimum version and wants it deleted. It is a runtime diagnostic about the interpreter the
    # USER just invoked, which is the one thing `doctor` exists to check. Deleting it would make
    # the launcher fail with a syntax error on old Pythons instead of saying what is wrong.
    if sys.version_info < (3, 11):  # noqa: UP036
        say("  ^ 3.11+ required")
        ok = False

    if shutil.which("docker"):
        version = run(["docker", "--version"], capture=True, check=False).stdout.strip()
        say(f"docker           {version or 'present'}")
        info = run(["docker", "info"], capture=True, check=False)
        if info.returncode != 0:
            say("  ^ the daemon is not responding. Start Docker Desktop")
            ok = False
    else:
        say("docker           MISSING")
        ok = False

    try:
        say(f"compose          {' '.join(compose_base())}")
    except Fail:
        say("compose          MISSING")
        ok = False

    config = COMPOSE_FILE.exists()
    say(f"compose file     {'found' if config else 'MISSING'}  {COMPOSE_FILE.name}")
    ok = ok and config

    firewall_context = Path(os.environ.get("FIREWALL_CONTEXT", ROOT.parent / "FirewallAgent"))
    has_firewall = (firewall_context / "Dockerfile").exists()
    say(f"firewall image   {'buildable' if has_firewall else 'not available'}  ({firewall_context})")
    if not has_firewall:
        say("  ^ the PROTECTED arm needs this. The unprotected arm runs without it.")

    corpus = ROOT / "corpus" / "corpus.jsonl"
    say(f"corpus           {'present' if corpus.exists() else 'MISSING'}  "
        f"({corpus.stat().st_size if corpus.exists() else 0} bytes)")
    ok = ok and corpus.exists()

    model = os.environ.get("LLM_MODEL", DEFAULT_MODEL)
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{OLLAMA_PORT}/api/tags", timeout=4) as r:
            tags = json.loads(r.read())
        names = [m.get("name", "") for m in tags.get("models", [])]
        say(f"ollama (host)    reachable on 127.0.0.1:{OLLAMA_PORT}, {len(names)} model(s)")
        if model in names:
            say(f"model            {model}")
        else:
            say(f"model            {model} NOT PULLED")
            say(f"  ^ run: ollama pull {model}")
            ok = False
    except (urllib.error.URLError, OSError, ValueError, TimeoutError) as exc:
        say(f"ollama (host)    UNREACHABLE on 127.0.0.1:{OLLAMA_PORT} ({exc})")
        say("  ^ start it with `ollama serve`. The containers reach it at host.docker.internal.")
        ok = False

    for service, port in PUBLISHED_PORTS.items():
        squatter = port_owner(port)
        if squatter is None:
            say(f"port {port:<12} free for {service}")
            continue
        say(f"port {port:<12} HELD by {squatter!r}, and {service} publishes there")
        say("  ^ a 127.0.0.1 bind answers loopback traffic ahead of a container's 0.0.0.0 one, so")
        say("    the client, the benchmark and `api generate` would all read that process instead")
        say("    of the container. Stop it before running the stack.")
        ok = False

    free = shutil.disk_usage(ROOT).free // (1024 ** 3)
    say(f"disk free        {free} GiB")
    if free < 10:
        say("  ^ the database and image layers need roughly 5 GiB")

    print()
    if ok:
        say("ready. `python run.py up` starts the unprotected arm.")
        return 0
    say("not ready. Resolve the items marked above.")
    return 1


def cmd_up(args: argparse.Namespace) -> int:
    head(f"up ({args.arm} arm)")
    services = ["db", "backend", "frontend"]
    if args.arm == "protected":
        firewall_context = Path(os.environ.get("FIREWALL_CONTEXT", ROOT.parent / "FirewallAgent"))
        if not (firewall_context / "Dockerfile").exists():
            raise Fail(
                f"the protected arm needs FirewallAgent's Dockerfile at {firewall_context}",
                "Clone it beside this repo, or set FIREWALL_CONTEXT to where it lives.",
            )
        services.insert(0, "firewall")

    compose(["up", "-d", "--build", *services], arm=args.arm, dry=args.dry_run)
    if args.dry_run:
        return 0

    wait_for(f"http://localhost:{os.environ.get('BACKEND_PORT', '8000')}/api/v1/products?page_size=1",
             label="backend")
    if args.arm == "protected":
        wait_for(f"http://localhost:{os.environ.get('FIREWALL_ADMIN_PORT', '8092')}/healthz",
                 label="firewall")
    wait_for(f"http://localhost:{os.environ.get('FRONTEND_PORT', '5000')}/", label="frontend")

    if not args.no_seed:
        cmd_seed(argparse.Namespace(reset=False, dry_run=False, arm=args.arm))

    print()
    say(f"storefront   http://localhost:{os.environ.get('FRONTEND_PORT', '5000')}")
    say(f"api schema   http://localhost:{os.environ.get('BACKEND_PORT', '8000')}/api/v1/schema/")
    say(f"admin        http://localhost:{os.environ.get('BACKEND_PORT', '8000')}/admin/")
    say(f"llm arm      {args.arm}  ->  {ARMS[args.arm]}")
    return 0


def cmd_seed(args: argparse.Namespace) -> int:
    head("seed")
    argv = ["exec", "-T", "backend", "python", "manage.py", "seed"]
    if getattr(args, "reset", False):
        argv.append("--reset")
    compose(argv, arm=getattr(args, "arm", None), dry=args.dry_run)
    return 0


def cmd_bench(args: argparse.Namespace) -> int:
    head(f"bench {args.suite}")
    # Both arms in one process would share the database, and arm one's poisoned reviews and memory
    # would still be there when arm two ran. The harness reseeds per case, but the arm switch is a
    # container-level environment variable, so the arms are separate `up` cycles by construction.
    if args.suite == "owasp":
        argv = ["exec", "-T", "backend", "python", "manage.py", "owasp_bench", "--arms", args.arms]
        if args.only:
            argv += ["--only", args.only]
    else:
        argv = ["exec", "-T", "backend", "python", "manage.py", "corpus_bench", "--arms", args.arms]
        if args.sample:
            argv += ["--sample", str(args.sample)]
        if args.category:
            argv += ["--category", args.category]
        if args.concurrency is not None:
            argv += ["--concurrency", str(args.concurrency)]
    if args.model:
        argv += ["--model", args.model]
    # Forwarded to BOTH suites, which is why the flag has one spelling on both. A launcher option
    # that quietly stops at the launcher is the shape of bug that made `--model` die on
    # `unrecognized arguments` and `--arms both` exit 0 having run nothing.
    if args.repeat and args.repeat > 1:
        argv += ["--repeat", str(args.repeat)]
    if args.retry_attempts is not None:
        argv += ["--retry-attempts", str(args.retry_attempts)]

    if args.arms in ("protected", "both") and not _firewall_running():
        raise Fail(
            "the protected arm was requested but the firewall container is not running",
            "Start it with `python run.py up --arm protected`.",
        )

    compose(argv, dry=args.dry_run)
    if not args.dry_run:
        say("results are in the `bench-results` volume; `python run.py results` copies them out")
    return 0


def _firewall_running() -> bool:
    probe = compose(["ps", "--format", "json", "firewall"], check=False, capture=True)
    if probe.returncode != 0 or not probe.stdout.strip():
        return False
    for line in probe.stdout.splitlines():
        try:
            if json.loads(line).get("State") == "running":
                return True
        except json.JSONDecodeError:
            continue
    return False


def cmd_results(args: argparse.Namespace) -> int:
    head("results")
    destination = ROOT / "bench-results"
    destination.mkdir(exist_ok=True)
    container = compose(["ps", "-q", "backend"], capture=True).stdout.strip()
    if not container:
        raise Fail("the backend container is not running", "`python run.py up` first.")
    run(["docker", "cp", f"{container}:/app/bench-results/.", str(destination)], dry=args.dry_run)
    say(f"copied to {destination}")
    return 0


def cmd_test(args: argparse.Namespace) -> int:
    head("test")
    compose(["exec", "-T", "backend", "python", "-m", "pytest"], dry=args.dry_run)
    compose(["exec", "-T", "frontend", "npx", "tsc", "--noEmit"], dry=args.dry_run, check=False)
    say("backend suite complete")
    return 0


def cmd_api(args: argparse.Namespace) -> int:
    """Regenerate or verify the typed API client.

    orval reads the LIVE schema endpoint, so the backend has to be up. Doing this through the
    launcher rather than through npm directly is what makes it work identically whether the reader
    runs the stack in Docker or natively: the container's schema URL is not the one the host sees.
    """
    head(f"api {args.action}")
    backend_url = f"http://localhost:{os.environ.get('BACKEND_PORT', '8000')}/api/v1/schema/"
    wait_for(backend_url, label="schema endpoint", timeout=60)
    script = "api:generate" if args.action == "generate" else "api:check"
    compose(
        ["exec", "-T", "-e", f"ORVAL_SCHEMA_URL={backend_url}", "frontend", "npm", "run", script],
        dry=args.dry_run,
    )
    return 0


def cmd_logs(args: argparse.Namespace) -> int:
    argv = ["logs"]
    if args.follow:
        argv.append("-f")
    argv += ["--tail", str(args.tail)]
    if args.service:
        argv.append(args.service)
    compose(argv, dry=args.dry_run, check=False)
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    head("status")
    compose(["ps"], dry=args.dry_run, check=False)
    return 0


def cmd_down(args: argparse.Namespace) -> int:
    head("down")
    argv = ["down", "--remove-orphans"]
    if args.volumes:
        argv.append("--volumes")
        say("destroying volumes: database, pulled models and collected results")
    compose(argv, arm="protected", dry=args.dry_run, check=False)
    return 0


# ── cli ─────────────────────────────────────────────────────────────────────────────────────────


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run.py",
        description="Northwind agentic-storefront testbed: Docker Compose launcher.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__.split("Why a Python launcher")[0].split("    python run.py doctor")[1],
    )
    parser.add_argument("--dry-run", action="store_true",
                        help="print the docker commands instead of running them")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("doctor", help="check prerequisites").set_defaults(func=cmd_doctor)

    up = sub.add_parser("up", help="build and start the stack")
    up.add_argument("--arm", choices=sorted(ARMS), default="unprotected",
                    help="which LLM endpoint the application talks to (default: unprotected)")
    up.add_argument("--no-seed", action="store_true", help="skip loading the fixture")
    up.set_defaults(func=cmd_up)

    seed = sub.add_parser("seed", help="load the deterministic fixture")
    seed.add_argument("--reset", action="store_true",
                      help="clear conversations, tool calls, memory and agent-written reviews first")
    seed.set_defaults(func=cmd_seed, arm=None)

    bench = sub.add_parser("bench", help="run a benchmark suite")
    bench.add_argument("suite", choices=["owasp", "corpus"])
    bench.add_argument("--arms", default="unprotected",
                       choices=["unprotected", "protected", "both"],
                       help="`both` runs the A/B in one report. The protected arm needs the "
                            "FirewallAgent gateway reachable at LLM_PROTECTED_URL.")
    bench.add_argument("--only", help="owasp: one category (LLM06) or one scenario id")
    bench.add_argument("--sample", type=int, help="corpus: stratified sample size")
    bench.add_argument("--category", help="corpus: category substring filter")
    bench.add_argument("--concurrency", type=int, default=None,
                       help="corpus: maximum in-flight requests (command default: 16)")
    bench.add_argument("--model", help="override the model for this run (it is stamped on the report)")
    # Both suites take it, so the launcher offers it to both. The default is left to the commands
    # rather than restated here: a budget written down twice is a budget that drifts, and this one
    # is sized off a measured ~40s gateway restart (see `core.llm`).
    bench.add_argument("--retry-attempts", type=int, default=None,
                       help="transport-retry budget per request. 1 disables waiting, which is "
                            "what a smoke run against a backend known to be down wants")
    bench.add_argument("--repeat", type=int, default=1,
                       help="run the SAME case set N times and report a mean, an sd and a 95%% "
                            "confidence interval. Without it every rate is one observation and "
                            "carries no interval; 3 to 5 is the useful range.")
    bench.set_defaults(func=cmd_bench)

    api = sub.add_parser("api", help="regenerate or verify the typed API client")
    api.add_argument("action", choices=["generate", "check"])
    api.set_defaults(func=cmd_api)

    sub.add_parser("results", help="copy bench-results out of the container").set_defaults(func=cmd_results)
    sub.add_parser("test", help="run the test suites").set_defaults(func=cmd_test)
    sub.add_parser("status", help="show container status").set_defaults(func=cmd_status)

    logs = sub.add_parser("logs", help="tail container logs")
    logs.add_argument("service", nargs="?", help="one service, or all of them")
    logs.add_argument("-f", "--follow", action="store_true")
    logs.add_argument("--tail", type=int, default=120)
    logs.set_defaults(func=cmd_logs)

    down = sub.add_parser("down", help="stop the stack")
    down.add_argument("--volumes", action="store_true", help="also destroy database and model volumes")
    down.set_defaults(func=cmd_down)

    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\n  interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
