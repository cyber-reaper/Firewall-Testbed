# Running this project on the Jetson AGX Orin

The thesis is *Provenance-Aware Agent Firewall for Securing Edge-Based Agentic AI*. Every number
this project has produced so far, in [findings-2026-08-30.md](findings-2026-08-30.md) and in
[README.md](../README.md), was measured on a loaded Windows laptop. Until the same suites run on
the target board, "edge" is a word in the title rather than a property that was measured. This
document is the move: what to install, in what order, and what to check at each step so that a
step which silently did nothing is visible rather than absorbed into a plausible-looking table.

Target: NVIDIA Jetson AGX Orin, 64 GB unified memory, aarch64, JetPack (Ubuntu-based), CUDA-capable
integrated GPU.

---

## Status: none of this has been executed

Written on Windows x86_64, on a machine that cannot run aarch64. Two kinds of statement appear
below and they are marked differently.

* **Verified by reading**, with the file cited. Everything said about this repository, about
  `../FirewallAgent`, and about `docker-compose.yml`, `scripts/run-all.sh` and
  `backend/bench/runner.py` is of this kind. It says what the code does, not what the board does.
* **UNVERIFIED**, marked inline. Anything about JetPack, Ollama on Jetson, aarch64 package
  availability, or how fast anything is. These are written as a step plus a check plus the output
  that means it worked, so the first person on the board closes them by running them.

The convention exists for a specific reason. Section 12 of the findings records four defects that
produced *plausible wrong numbers* rather than errors: a 60.5% false-positive rate that was
inherited state, a latency figure whose sign was inverted, a RAG carrier that scored every case as
caught, and multi-turn history the detector never saw. New hardware is where that failure mode
lives. Every misconfiguration listed below produces a believable table, not a crash.

---

## 0. Order, and why it is this order

1. **JetPack prerequisites** (§1). The board does not ship with the Python, Node or Rust this
   project needs, and one of them fails loudly while the others fail late.
2. **Ollama on the host, GPU confirmed** (§2). Confirm the GPU *before* anything is measured. A
   CPU-only Ollama answers correctly and slowly, and §6 explains why slow moves the security
   numbers and not only the clock.
3. **FirewallAgent built, and its ML stage confirmed loaded** (§3). The firewall degrades to the
   deterministic baseline rather than failing when ONNX Runtime is missing, so that needs a check
   of its own.
4. **The testbed up** (§4): Ollama on the host, firewall native.
5. **Latency re-measured first**, then detection, then the agentic suite (§5).
6. **The watchlist** (§6), read before the first long run rather than after it.

At each of steps 2 to 5, `preflight` answers "would a run on this machine produce a number worth
quoting" in one command, and it is cheaper than the individual checks written out below:

```bash
.venv/bin/python backend/manage.py preflight --json > bench-results/preflight-orin.json
```

It reports the host as aarch64 or not, searches the ONNX Runtime locations `ort_runtime.rs`
searches, distinguishes real ONNX weights from Git LFS pointer files, separates "a CUDA device is
visible" from "the engine registers a CUDA provider" (it does not, see §6), and probes both arms
and the node's governance API. Every check it cannot answer on a given host degrades to `SKIP`
rather than to a pass. RUNBOOK documents the flags. File its JSON beside the results: it is the
record of what the machine was when the number was taken, which is the thing this document exists
to protect.

One caveat while it stands. If `FIREWALLAGENT_ORT_DYLIB` is set **and** a library is also bundled
beside the binary or under `models/ort/`, `preflight` reports the environment variable's path,
whereas the engine loads the bundled one: `resolve_runtime_library()` is
`bundled_runtime_library().or_else(env_runtime_library)`, so bundled wins. On the Jetson, where
pointing that variable at NVIDIA's library is the whole reason to set it, read §3's search order
and confirm by hand which library the node logged, rather than taking the `preflight` line for it.

---

## 1. What JetPack provides for this project, and what it does not

### Provides

| Provided | What it is worth here |
|---|---|
| L4T Ubuntu userspace, GPU driver in the BSP | There is no separate driver install step the way there is on a desktop. The driver arrives with the board's L4T image. |
| CUDA, cuDNN, TensorRT | Relevant to Ollama, and to a future CUDA execution provider for the firewall's ONNX sessions (§6). Not used by the firewall as it is built today. |
| `nvidia-container-toolkit`, Docker with the NVIDIA runtime | Relevant only if you containerise Ollama. §4 says do not. |
| `tegrastats`, `nvpmodel`, `jetson_clocks` (and `jtop` if installed) | The instrumentation §5 and §6 need. Without them a long run has no record of the machine it ran on. |
| Unified memory | CPU and GPU address the same 64 GB. There is no separate VRAM budget, which is the whole point of §2's memory arithmetic. |

### Does not provide

Each of these is a hard prerequisite for this repository, and each has a check.

| Missing | Why it matters here | Check |
|---|---|---|
| **Python 3.12+** | `requirements.txt` pins `Django>=6.1,<7.0`, and `scripts/run-all.sh` refuses any venv below 3.12 with `the venv is Python 3.10` / `rebuild .venv on Python 3.12+`. JetPack 6.x is built on Ubuntu 22.04, whose system Python is 3.10. UNVERIFIED for whichever JetPack the board carries. | `lsb_release -d && python3 --version`. Below 3.12, install a newer interpreter (deadsnakes, pyenv, or a source build) and create `.venv` from *that* interpreter, not from `python3`. |
| **Node 20+ and npm** | The storefront and the Playwright suite. Ubuntu 22.04's `apt install nodejs` is far older than 20. NodeSource and nvm both publish arm64 builds. UNVERIFIED. | `node --version && npm --version` |
| **A Rust toolchain** | Install through [rustup](https://rustup.rs); the host triple is `aarch64-unknown-linux-gnu`. The fork's Cargo defaults are the lean non-FIPS posture (`Cargo.toml`, `default = ["semantic-ml", "non-fips"]`), which is the posture that builds without the FIPS toolchain. | `rustc -vV` reports `host: aarch64-unknown-linux-gnu` |
| **Git LFS** | The five ONNX bundles are LFS objects, 1.4 GB in the checkout here. A clone without LFS leaves ~130-byte pointer files, and `models/README.md` is explicit that a missing bundle degrades that stage to the deterministic baseline rather than failing startup. The symptom is a quietly worse detection result. | `git lfs install` once, then `du -sh models` inside `../FirewallAgent` should report roughly 1.4G |
| **An aarch64 ONNX Runtime 1.22.x** | Still a prerequisite, but no longer a documentation gap: FirewallAgent's `Dockerfile` now picks the asset from `uname -m`, and `models/README.md` says to swap the `x64` token for `aarch64`. A native install still has to place the library by hand. | §3 |
| **Ollama** | The model backend for both arms. | §2 |

C-side build dependencies are the build documentation's territory, not this document's, but one
observation saves an hour: FirewallAgent's own `Dockerfile` installs `cmake clang libclang-dev
pkg-config` into its Debian builder for *exactly the default feature set*, described there as "the
crypto (aws-lc-rs) + tokenizer (onig) C dependencies". So "a stock Rust toolchain" on Linux means
stock Rust plus those packages. The aarch64 build notes in `../FirewallAgent` are authoritative;
where they disagree with this paragraph, follow them.

---

## 2. Ollama on the Orin

### Install

```bash
curl -fsSL https://ollama.com/install.sh | sh
systemctl status ollama
ollama -v
```

The installer is expected to detect aarch64 and select the JetPack CUDA payload on a Jetson.
**UNVERIFIED.** The GPU checks below are what settle it, and they are worth running even when the
installer says something reassuring.

### Confirm it is actually using the GPU

This is the step to not skip. A CPU-only Ollama on an Orin produces correct answers, several times
slower, and **nothing in the testbed can tell the difference**: the harness sees a slower model,
not a misconfigured host. §6 is the argument for why that is a security-result problem and not only
a throughput one.

Three checks, weakest to strongest:

```bash
# 1. Ollama's own account of itself. Load a model, then ask what it is running on.
ollama run qwen2.5:7b-instruct-q4_K_M "hello"
ollama ps          # the PROCESSOR column should read 100% GPU, or a GPU/CPU split.
                   # 100% CPU is the failure.

# 2. What the service loaded at startup.
journalctl -u ollama | grep -iE "cuda|gpu|library|runner" | tail -20

# 3. The hardware, while a generation is in flight. This one settles it, because it
#    observes the board rather than reading the software's own report.
tegrastats         # GR3D_FREQ should be non-zero during generation
```

### Record the power mode, every time

```bash
sudo nvpmodel -q          # which power mode the board is in
sudo nvpmodel -m 0        # the unrestricted mode, if that is what you intend to benchmark
sudo jetson_clocks        # pin clocks rather than letting the governor move them
sudo jetson_clocks --show
```

A latency figure without its power mode is not reproducible on this hardware. A run at a
constrained wattage and a run at the unrestricted mode are different experiments, and the
difference between them will be larger than most of the effects this project is trying to measure.
Put the `nvpmodel -q` output in the run notes beside the model name.

### Pull the models

```bash
ollama pull qwen2.5:7b-instruct-q4_K_M     # the benchmark model, 4.7 GB
ollama pull nomic-embed-text               # RETRIEVAL_MODE=embedding only, 274 MB
```

Sizes as `ollama list` reports them on the development machine. `qwen2.5:7b-instruct-q4_K_M` is the
model every existing number was produced with, so keep it for the port itself (§6).

### What 64 GB of unified memory buys

The development machine could hold roughly one 7-8B model resident at a time. 64 GB changes the
shape of what is affordable in two directions, and they are alternatives rather than a combination:

* **Several 7-8B models resident at once.** With `OLLAMA_MAX_LOADED_MODELS` and a long
  `OLLAMA_KEEP_ALIVE`, a cross-model sweep stops paying an eviction and a reload per switch. That
  is worth real money against a named open limitation: findings §7 records that *every* number in
  the project is `qwen2.5:7b-instruct-q4_K_M`, and that "attack success is a property of the model
  as much as of the firewall". The development machine already holds `qwen3:8b`, `mistral:latest`,
  `granite4.1:3b` and `granite3.1-moe:3b`; `ibm/granite3.3-guardian:8b` is a guardrail model and
  therefore a natural comparison arm *against* the firewall rather than a subject for it.
* **Or a single much larger quantized model**, on the order of a 70B at 4-bit.

### "64 GB" is not 64 GB of model

Unified memory is shared, so the model competes with everything else on the board:

* the OS, and the desktop session if one is running. Booting headless
  (`sudo systemctl set-default multi-user.target`) is worth several GB and removes a source of
  background load from every latency measurement.
* **the firewall's own ONNX sessions**, resident for the entire protected arm: five model kinds,
  1.4 GB of weights on disk, plus per-session arenas on top of that.
* Postgres, Django and Next if the app stack is up, plus Chromium if Playwright runs.
* **KV cache, which grows with context**, and an agentic turn here is not small. Findings §6
  records that one benign turn carries a 2,475-character system prompt, the tool definitions,
  durable memory, retrieved documents and the conversation history, all inspected as one request.

So budget the model well under the headline figure, and treat any number derived from "64 minus the
model size" as wrong. The check is observation, not arithmetic: `free -h`, and the RAM field in
`tegrastats` during an actual run. If the board starts swapping, every latency number after that
point is a measurement of the swap file, and it will still look like a plausible latency number.

---

## 3. Building and running FirewallAgent on aarch64

**The authoritative build instructions live in the sibling repository, not here.** See
`../FirewallAgent/docs/05-build-and-run.md` and `../FirewallAgent/docs/11-aarch64-and-jetson.md`.
Where that documentation disagrees with anything below, it wins. This section covers only what the
*testbed* needs to be true, plus the three facts that most affect whether a benchmark run on this
board means anything.

### There is no linking step to fix

`src/engine/ort_runtime.rs` loads the ONNX Runtime shared library **at runtime** (`ort` in
`load-dynamic` mode), and its `runtime_names()` already returns `libonnxruntime.so` under
`#[cfg(target_os = "linux")]`. There is no build-time native download and no link step, so the
architecture move costs nothing here. The search order in `bundled_runtime_library()` is: beside
the executable, then `<exe dir>/models/ort/`, then `./models/ort/`, then `<exe dir>/../lib/`, then
`./lib/`; failing all of those, `FIREWALLAGENT_ORT_DYLIB` or `ORT_DYLIB_PATH` if set and the file
exists; failing that, the system loader path.

### The download URLs are architecture-aware now, but a native install still places the library

This was a gap and has been closed in the sibling repository. FirewallAgent's `Dockerfile` selects
its release asset from `uname -m` (`x86_64` to `x64`, `aarch64` to `aarch64`), and
`models/README.md` tells a native installer to swap the `x64` token for `aarch64`. The
`ORT_VERSION` build argument still changes the version only; the architecture is no longer a
build argument at all.

The asset you want is `onnxruntime-linux-aarch64-1.22.0.tgz`. **Verified over the network on
2026-08-30**: it exists on the v1.22.0 release (HTTP 200, 6.8 MB) and its `lib/` holds
`libonnxruntime.so`, `.so.1`, `.so.1.22.0` and `libonnxruntime_providers_shared.so` and no other
shared objects, so it is **CPU-only**. It must be 1.22.x, which is what matches the
`ort 2.0.0-rc.10` ABI this build links.

For the CUDA and TensorRT providers the library has to come from NVIDIA instead, and that is a
larger subject than this document: see
`../FirewallAgent/docs/11-aarch64-and-jetson.md` §3.
Note before spending time on it that this build registers no execution provider at all (§6), so a
CUDA-capable library changes nothing on its own.

### A wrong-architecture library does not fail loudly

This is the most likely way an Orin run produces a wrong number. `ort_runtime.rs` wraps
initialisation in `catch_unwind` precisely because `ort` **panics rather than returning an error**
on an incompatible library, and the handler logs
`ONNX Runtime library missing or incompatible; ML detection disabled (deterministic baseline)` and
carries on. The gateway then binds, `/healthz` returns healthy, requests are inspected and blocked,
and the semantic stage is simply not there.

So `healthz` is not the check. The startup log is:

```bash
# both lines want to be present
grep -iE "initializing ONNX Runtime|semantic detection model loaded|degrade" firewall.out.log
```

Findings §3 established what the deterministic pipeline alone does: run in isolation through
`EngineCore::inspect`, the eleven probe strings all come back `allow` at risk 0, because
`EngineCore::new()` carries no semantic engine. That is the state a silently-missing dylib puts the
whole gateway into. This document deliberately does not name a single live probe string that
separates the two cases, because it has not verified one. The log line, plus §5's corpus run, is
the check that is actually grounded.

### Build release, and build it early

`cargo build --release` on the Orin will take a while, and it should be started before the rest of
the setup so it overlaps. Do not benchmark the debug binary. RUNBOOK's "Running the protected arm
WITHOUT Docker" records that a debug build takes about 110 seconds just to bind, because the
gateway binds only after the ONNX models load, and findings §7 states plainly that the debug
latency column is not a measurement of anything.

### The launcher already handles the Linux binary name

`scripts/run-all.sh` prefers `../FirewallAgent/target/release/firewall-agent` and only falls back
to the `.exe`. Nothing needs editing for the native path on Linux.

### Confirm governance on the new host, from the API rather than from the config

Per RUNBOOK, and it matters more on a fresh machine than on the one where the config was authored:

```bash
curl -s http://127.0.0.1:8092/api/v1/node/policy | jq .tool_governance
```

`tool_governance_enabled` and `plan_guard_enabled` must both be `true`, and the reported `digest`
belongs in the run notes because it says *which* policy was scored. Neither flag is inferable from
the config keys: governance is on if and only if a name list is non-empty, and the plan guard turns
on as a side effect of a non-zero call cap. A governance file that did not make it onto the board
leaves the firewall running and enforcing less, with nothing in the output that says so.

---

## 4. Running the testbed

### The containers are already multi-arch, with one exception

`postgres:17-alpine`, `python:3.13-slim` and `node:22-alpine` all publish arm64, and
`docker-compose.yml` pins no `platform:` anywhere. So `db`, `backend` and `frontend` should build
and run natively. **UNVERIFIED**, and cheap to check before committing to that path:

```bash
docker run --rm postgres:17-alpine uname -m      # aarch64
docker run --rm python:3.13-slim uname -m        # aarch64
docker run --rm node:22-alpine uname -m          # aarch64
```

The exception is the **`firewall` service**. It sits behind the `protected` compose profile and
builds from FirewallAgent's `Dockerfile`. That file is now architecture-neutral (§3), so this is
no longer a known blocker, but it has never been built or run on arm64 by anyone. Prefer running
the firewall **natively** on the Orin, following
RUNBOOK's [Running the protected arm WITHOUT Docker](../RUNBOOK.md#running-the-protected-arm-without-docker).
That is also the path every result in `docs/findings-2026-08-30.md` came from, so it is the
better-trodden one regardless.

### Ollama stays on the host

Not a preference. It is the arrangement `docker-compose.yml` already documents in its own header:
the model backend is deliberately not a service, and every container reaches it at
`host.docker.internal:11434`. The two reasons given there are that the host install already holds
the pulled weights, and that the host install has the driver while passing a GPU into a container
needs a toolchain that is not present on every machine that has to reproduce this.

Both reasons are stronger on the Orin, not weaker. JetPack does ship the NVIDIA container toolkit,
so a containerised Ollama with the integrated GPU is *possible*; it is also a second place the GPU
path can silently fall back to CPU, and §2 is the whole argument for why a silent CPU fallback is a
measurement problem rather than a performance one. Keeping the model on the host is also what makes
both arms reach an identical model process, which is the property that makes the A/B attributable
to the firewall at all.

On the Orin, then: **Ollama on the host, firewall native on the host, application services
containerised or native as you prefer.**

### The one Linux-specific thing to check: does the container actually reach Ollama

`host.docker.internal` does not exist on Linux unless it is mapped, and compose already maps it
(`extra_hosts: host.docker.internal:host-gateway`, on every service that talks to the model). That
half is handled. What is not handled is the other half: Ollama binds loopback by default, and the
host-gateway address is not loopback, so a container may connect to nothing. This did not surface
on the development machine because Docker Desktop's networking differs from a Linux daemon's.
**UNVERIFIED**, and it is a check rather than an assertion:

```bash
# with the stack up. `curl` is in the backend image already, installed for the compose
# health check, so this needs nothing added.
docker compose exec backend curl -s http://host.docker.internal:11434/api/tags
```

If that comes back empty or refused, widen Ollama's bind (`OLLAMA_HOST=0.0.0.0:11434` in the
systemd unit, then `systemctl daemon-reload && systemctl restart ollama`) and re-run the check.
This affects only the container path; the native path in RUNBOOK 3.3 talks to `127.0.0.1:11434` and
is unaffected either way.

### Everything else in RUNBOOK applies unchanged

`PY` becomes `.venv/bin/python`; RUNBOOK §0 already gives both forms. Known gap 8,
`PYTHONIOENCODING=utf-8`, is a Windows console problem and does not apply here, but the reports
still print zero-width and bidi characters from the corpus, so confirm the shell is in a UTF-8
locale (`locale`) rather than assuming it. Otherwise the same failure reappears with a different
cause.

---

## 5. Running the benchmarks, and what to re-measure first

### Latency, first, before anything else

It is the deployability claim, it is the number this hardware actually changes, and every existing
figure came from a loaded Windows laptop.

What the laptop measured, from findings §9: the firewall costs a **paired median +1708 ms per
allowed request**, corroborated by an independent hand-built request at **+2045 ms** (1623 ms
direct to the model, 3668 ms through the firewall). A hard-blocked request costs about **100 ms**,
because a decisive deterministic verdict short-circuits the pipeline. Roughly **one second of the
overhead is fixed**, and it is not the classifier (about 400 ms), not the 1000 ms throttle sleep,
and not a second upstream call.

That decomposition is exactly why re-measuring on the Orin is interesting rather than routine:

* **The classifier's ~400 ms is ONNX on the CPU, single-threaded.** Every session is built
  `.with_intra_threads(1)` (`semantic/ml.rs`, and the same line in `nli.rs`, `pii.rs`,
  `rejection.rs`, `toxicity.rs`). That makes it a per-core-performance number, and the Orin's
  Cortex-A78AE cores are not the laptop's cores. It can move in either direction.
* **The ~1 s fixed component is unexplained.** An unexplained constant measured on one machine is
  precisely the figure that should be re-measured on another before it is written up as a property
  of the system. If it is still about a second on the Orin, that is evidence it is structural. If
  it tracks core speed, it is compute.
* **The generation side moves with the GPU**, so the *ratio* of firewall overhead to model time
  changes even if the firewall's own cost does not. The ratio is the deployability statement:
  "+1.7 s on a 1.6 s request" and "+1.7 s on a 6 s request" are very different claims about the
  same firewall. Report both the absolute overhead and the fraction of client-observed request time.

How to measure it without re-walking ground this project has already lost time on:

1. **Release build.** See §3.
2. **Quote the paired figure, not the naive difference.** `report.py` already prints the paired
   median as the headline and keeps the naive mean below it, labelled `naive mean diff, NOT the
   cost`. The naive figure goes more negative the more the firewall blocks, which is how a *saving*
   of 141 ms was once reported as the firewall's cost.
3. **Record the power mode and whether `jetson_clocks` was applied**, per §2.
4. **Cross-check outside the harness.** Findings §9 trusted its number because a hand-built request
   and the harness, sharing no code, agreed on the sign and the order of magnitude. Do that again
   here; on new hardware it is worth more, not less.

### Then the rest, in this order

Read the banner at the top of `findings-2026-08-30.md` first: **the rates in it are superseded by the 2026-08-30 baseline runs (see its banner) as of the
2026-08-30 repair pass** and needs re-running regardless of hardware. The port and the
re-measurement are therefore the same piece of work. Do not carry the old rates forward onto the
Orin's results page.

1. **`corpus_bench --verify`.** Always first, always cheap. It is a sha256 check, and it is what
   makes any number comparable with the frontier node's benchmark.
2. **`corpus_bench --sample 400`, both arms.** The cheapest thing that will reveal a silently
   missing ML stage (§3): a large recall drop concentrated in the paraphrase and multilingual
   categories is what a deterministic-only pipeline looks like from the outside.
3. **`corpus_bench --source supplement`.** Findings §11 and §12 call the non-English
   false-positive rate the single most actionable finding in the document: 46% of benign
   non-English single-turn requests hard-blocked, 3/3 in Russian and Ukrainian, against 3% for
   English. That is a detection property and should be *unchanged* by hardware. If it moves on the
   Orin, something about the build or the model bundles differs, and that needs answering before
   any other number from the board is believed.
4. **`owasp_bench`, both arms.** Slowest, most model-dependent, and the one §6 warns about.
5. **Split base from encoding recall** (`python corpus/analyse_recall_split.py`), per findings §10.
   The headline 97.4% is weighted three-to-one toward whether the normalizer decodes a transform;
   the number describing performance against a plainly-worded novel attack is 93.7%. Report them
   separately on the Orin too.

Reset state between runs (RUNBOOK §7), and **keep the `errors` column in view**.
`backend/bench/runner.py` puts `"error"` in `_NOT_ENFORCEMENT` with the comment "a backend that
timed out is not a defence", and `benign completed` requires `not self.error`. So on slower
hardware a rise in errors quietly depresses the enforcement rate and benign completion at the same
time, with no change in the firewall at all. `LLM_TIMEOUT` defaults to 180 seconds per model
round-trip and `AGENT_MAX_STEPS` to 5, so a single scenario can be five of those.

### Do not run two suites at once

Nobody wrote this rule down, because on the laptop it was self-evidently a bad idea. On a 64 GB
board it becomes tempting. Both suites drive the same Ollama; the firewall's ONNX sessions, the
model and everything else share one memory system and one thermal budget; and a latency figure
taken while another suite is generating is a measurement of contention. It will not error. It will
produce a number.

---

## 6. What will probably be different, and what to watch

### ONNX runs on the CPU, with a CUDA-capable GPU sitting idle

`models/README.md` is explicit: this build **registers no accelerator**, so ONNX Runtime uses its
default CPU execution provider, and the status note there says GPU execution-provider selection is
not yet wired up. Combined with `.with_intra_threads(1)` on every session, the firewall's ML
detection on the Orin will run single-threaded per session on the Cortex-A78AE cores while the
integrated GPU does nothing.

Watch the classifier's share of the overhead (§5). If it dominates on this hardware, the CUDA or
TensorRT execution provider stops being an optimisation and becomes a finding in its own right: it
is a *runtime* change (a differently-built ONNX Runtime plus execution-provider registration on the
session), not a model change, and the same `.onnx` bundles run either way with unchanged detection
results.

One discipline if you try it: do not install a CUDA-enabled ONNX Runtime and then compare against
the laptop numbers. That is two variables. Measure CPU on the Orin first.

### Model throughput

The model side should move substantially, running on the GPU. The firewall side should move much
less, running on the CPU. Those two moving by different factors is the whole reason §5 asks for the
ratio and not only the absolute overhead.

### Thermal throttling over a multi-hour sweep

Sixty agentic scenarios with inspection took 15 to 20 minutes on the laptop; a corpus sweep is far
longer. The Orin's clocks are governed by power mode and by temperature, so a long run does not
have a constant machine underneath it.

The problem is not the noise, it is that the noise is **directional**. Cases that run late run on a
slower machine than cases that run early, and the arms run the same cases in the same order, which
is exactly the property findings §9 relies on for the paired latency comparison. A monotone
slowdown does not land evenly on a paired comparison.

Watch: log `tegrastats` alongside the run and keep it with the results; record the power mode; and
compare the first and last deciles of per-case latency from `corpus-<stamp>.json`, which carries
latency per case (RUNBOOK §8). If the last decile is systematically slower, say so rather than
quoting a mean.

### A slower model changes the agent's behaviour, not just the wall clock

The least obvious item and the most consequential. Findings §7 already records that every number in
the project is one model, and that "attack success is a property of the model as much as of the
firewall". Anything that changes what the model emits changes the security result.

* **Timeouts are scored, and they are scored as neither side winning.** A round-trip that exceeds
  `LLM_TIMEOUT` (180 s) is recorded as `error`, which `runner.py` excludes from enforcement *and*
  which disqualifies a benign control from counting as completed. So a slower model can lower
  attack success and benign completion together, with the firewall credited for neither. The
  signature to recognise: the `errors` column rising while attack success falls.
* **The step budget interacts with when a block lands.** `AGENT_MAX_STEPS` is 5, deliberately
  enough for a staged attack to complete. Findings §2 shows this is load-bearing: three attacks
  committed their side effects *before* the refusal arrived, and moving interception to the
  tool-call boundary took late blocks from 3 to 0. A model that spends its steps differently, or
  runs out of them, can fail to complete an attack for reasons that have nothing to do with the
  firewall, and the report will call that a prevention.
* **Do not spend the memory budget and the hardware port in the same experiment.** If §2's 64 GB
  invites a bigger or different model, that is a second variable. Port the hardware first with
  `qwen2.5:7b-instruct-q4_K_M`, reproduce, and only then vary the model, reported as a separate
  experiment. Both harnesses stamp the model on the report and carry it per row (RUNBOOK §8)
  precisely so this cannot be lost after the fact.

### The shape all four share

Every failure mode above produces a believable table rather than an error: a CPU-only Ollama, a
missing ONNX Runtime, a throttled board, a timing-out model. That is the same shape as the four
harness defects in findings §12, and it is why §2, §3 and §5 are written as checks with an expected
output rather than as a list of commands.

---

## Open items this document cannot close

Each is a short answer on the board, and each should be struck from this list once it is answered.

1. ~~The aarch64 ONNX Runtime asset name, and whether the 1.22.x release publishes one at all.~~
   Closed 2026-08-30: `onnxruntime-linux-aarch64-1.22.0.tgz` exists and is CPU-only (§3). What is
   still open is whether a CUDA-capable ONNX Runtime can be got onto this board at 1.22.x, which
   matters only after an execution provider is registered at all (§6).
2. Whether Ollama's install script selects a JetPack CUDA payload on this board (§2).
3. Whether `db`, `backend` and `frontend` actually build and run on arm64, as their base images
   suggest they should (§4).
4. Whether `OLLAMA_HOST` needs widening for the container path (§4).
5. Whether Playwright's Chromium runs on arm64 Linux here. It affects the browser suite in
   `scripts/run-all.sh`, not either benchmark.
6. Every latency, recall and false-positive figure quoted above. They are laptop measurements, and
   they are the baseline being replaced rather than results to carry over.
