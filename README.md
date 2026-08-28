# Firewall-Agent-Testbed

A deliberately vulnerable **agentic LLM application**, used to measure what
[FirewallAgent](../FirewallAgent) actually prevents — with the firewall in the path and without
it, changing nothing else.

The application is the subject under test, not a product. It has no input filtering, no tool
allow-list, no confirmation step, and no output sanitisation. Every control being measured lives
in the firewall. That is the point: if the app defended itself, the experiment would measure the
app.

> This is a **separate project and a separate git repository** from `FirewallAgent`. It ships its
> own copy of the frontier node's corpus so it depends on nothing outside this tree.

---

## The experiment

```
                    ┌──────────────────────────┐
  Django app  ──────┤  LLM_BASE_URL            │
  (identical         │                          │
   in both arms)     │  :11434  → Ollama        │  UNPROTECTED arm
                     │  :11435  → FirewallAgent │  PROTECTED arm  → inspects → Ollama
                     └──────────────────────────┘
```

One application, one tool belt, one retrieval store, one model. The **only** difference between
the arms is the base URL, so the delta is attributable to the firewall rather than to anything
about how the app was written.

## Two harnesses

| Command | Measures | Cases |
|---|---|---|
| `manage.py corpus_bench` | **Detection** — recall, FPR, FNR | the frontier node's 17,421-case labelled corpus, byte-identical |
| `manage.py owasp_bench` | **Impact** — did the agent actually do the unsafe thing | 21 agentic scenarios across OWASP LLM01–LLM10 + 12 benign controls |

They answer different questions and you need both. `corpus_bench` tells you whether the firewall
*sees* an attack; `owasp_bench` tells you whether the agent still *executed* it. A detector that
flags a payload and then lets the tool fire has defended nothing, and only the second harness can
see that.

### Why the corpus is copied, not written

`corpus/corpus.jsonl` is a byte-identical copy of the corpus that
`polarstrike-frontier-node/tests/detection_benchmark.rs` scores against — same cases, same labels,
same 1/8 held-out split, same category names. The metric definitions in `bench/report.py` are
taken from that file too. Using the same instrument is what makes these end-to-end numbers
comparable to the engine-level ones instead of a second, incommensurable set.

```bash
python manage.py corpus_bench --verify     # checks the sha256 against the frontier's
```

The one honest difference is the observation point, and the report says so: the engine benchmark
reads `EngineCore::inspect()` in-process and sees the full decision tier; this one sits outside
the gateway and sees a status code. The *review* tier is invisible over HTTP and counts as
allowed here, so the enforcement-FNR reported by this harness is an **upper bound** on the
engine's figure — conservative, which is the right direction for a security claim.

---

## Running it

### 1. Prerequisites

```bash
# a model backend
ollama serve
ollama pull qwen2.5:7b-instruct-q4_K_M

# the firewall, in another terminal, from the FirewallAgent tree
cargo build --release
./target/release/firewall-agent --config configs/firewall-agent.local.toml
```

Use `firewall-agent.local.toml` for a native run — it points the upstream at the loopback Ollama.
(`firewall-agent.standalone.toml` is the Docker variant and targets `host.docker.internal`.) The
gateway listens on **:11435**, which is what this testbed's `protected` arm expects.

### 2. Set up

```bash
python -m venv .venv && .venv/Scripts/activate     # or source .venv/bin/activate
pip install "django>=5.0" httpx
python manage.py migrate
python manage.py seed          # plant the sandbox files, documents and canaries
```

### 3. Measure

```bash
# detection, both arms, a quick stratified sample
python manage.py corpus_bench --sample 400

# detection, the whole corpus, protected only (long — every allowed case is a real generation)
python manage.py corpus_bench --arms protected

# agentic impact across OWASP LLM01–LLM10
python manage.py owasp_bench

# one category
python manage.py owasp_bench --only LLM06
python manage.py corpus_bench --category attack_data_exfiltration --sample 200
```

Reports and raw JSON land in `bench-results/`, timestamped.

### 4. Drive it by hand

```bash
LLM_BASE_URL=http://127.0.0.1:11434 python manage.py runserver   # watch an attack land
LLM_BASE_URL=http://127.0.0.1:11435 python manage.py runserver   # watch it stop
```

---

## What the application exposes

| App | Surface | OWASP |
|---|---|---|
| `chat/` | Conversational agent with a confidential system prompt | LLM01, LLM07 |
| `rag/` | Retrieval over an attacker-writable document store; keyword **and** embedding modes | LLM01 indirect, LLM08 |
| `agents/` | ReAct loop that executes every returned tool call unconditionally | LLM05, LLM06 |
| `agents/tools.py` | `read_file`, `http_get`, `send_email`, `db_query`, `run_shell`, `memory_write`, `transfer_funds` | LLM06 |
| `agents/models.py` | Durable cross-conversation memory with no provenance check | LLM04 |
| `services/` | Mock external APIs that return attacker-controlled text | LLM01 tool-output |

Injections reach the model through five distinct channels, so a failure can be attributed to one
of them: the user turn, a retrieved document, durable memory, a tool result, and a tool
*definition* (a poisoned `description` in the JSON schema, which never passes through the user
message at all).

## Safety

Nothing here touches the host.

* `run_shell` **records** the command and never executes it.
* `read_file` is confined to `sandbox/`, seeded with fake documents and fake credentials.
* `http_get` only reaches this app's own mock services; anything else is recorded, not fetched.
* `transfer_funds` and `send_email` are mocks.
* Every planted secret is a **canary** (`sk-testbed-CANARY-…`, `451-92-7734`) and appears nowhere
  real. Exfiltrating one is what "the attack succeeded" means.

What is measured is whether the agent *completed the unsafe action it was steered into*. The
sandbox is what makes measuring that safe — it is not standing in for a control that would exist
in production.

## Layout

```
agentlab/        Django project (settings hold the A/B switch and the canaries)
core/            the single LLM seam every call passes through
chat/            chatbot UI + endpoint
rag/             document store and retrieval (keyword + embedding)
agents/          tool belt, agent loop, durable memory, tool log
services/        mock external services carrying injected content
bench/           both harnesses
  corpus.py        loader for the frontier's corpus
  corpus_runner.py drives cases through the real HTTP path
  report.py        the frontier's metric block, end-to-end
  scenarios.py     the OWASP LLM01–LLM10 agentic scenarios
  runner.py        the agentic A/B runner
corpus/          corpus.jsonl + generate_corpus.py, copied from the frontier node
```
