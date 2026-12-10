# Night Watch

Night Watch is a stateful, ordered banking rule interpreter for BYTE CITY AI Hackathon, RUET CSE Fest 2K27. It compiles the risk desk's English rules and enforces them; it does not invent a fraud policy. The included `problem_set/` files are the original organizer materials.

## Run locally

Tested with Python 3.13.5 on Linux. The service is intentionally a **single process, single Uvicorn worker**. It supports many concurrent independent sessions within that worker.

```bash
python -m venv .venv
source .venv/bin/activate                 # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m scripts.replay_night
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
```

In another terminal:

```bash
curl http://127.0.0.1:8000/health
python -m scripts.replay_night --base http://127.0.0.1:8000
python -m scripts.load_test --base http://127.0.0.1:8000
python -m scripts.restart_smoke
```

A practice session uses a fixed official session ID; a second replay against the same server returns cached responses. Start a fresh server or empty test database for a genuinely cold replay. The load test generates unique session IDs. Never load-test organizer infrastructure.

## Configure the English compiler

The deterministic local compiler works without a network or credentials. The rule wording is deliberately free, so **configure and verify an AI compiler provider before submission** if the live service can use one reliably. The provider is used only at SESSION_START and RULES_UPDATE, never for transaction decisions. The local compiler is a fallback, not a proof of general English translation accuracy.

Set these environment variables in the hosting dashboard or your shell, not in tracked code:

| Variable | Default / purpose |
|---|---|
| `NW_API_KEY` | secret API key (also accepts `OPENAI_API_KEY`) |
| `NW_API_BASE` | `https://api.openai.com/v1`; trusted OpenAI-compatible chat-completions base |
| `NW_MODEL` | `gpt-4.1-mini` (configurable example, live availability not verified) |
| `NW_COMPILER_MODE` | `provider_first`; `local_first` or `local_only` also supported |
| `NW_COMPILER_TIMEOUT` | `4.8` seconds; keep within the request budget |
| `NW_DB_PATH` | empty = memory-only; writable durable SQLite file for restart recovery |
| `PORT` | `8000` in container; configure Uvicorn port when running directly |

```bash
export NW_API_KEY='your-secret-key'
export NW_COMPILER_MODE=provider_first
python -m scripts.preflight
```

The preflight directly invokes the provider and checks four independent translations; fallback cannot hide a failure. Choose a model/provider that actually returns correct JSON within the budget. The default model is not a verified live service in this package. See `docs/DEPLOYMENT.md`.

## HTTP contract

`GET /health` returns HTTP 200 `{"status":"ok"}`. `POST /decide` accepts every official event type. ACK responses are exactly the four required core fields; money responses include decision, reasons, matches, actions, balance and explanation, plus facts when rules are evaluated. Error bodies are `{"error":"CODE"}`. Schema and account validation precede sequencing; invalid requests never consume seq. A failed valid compilation is 422 and consumes seq, retaining the previous ruleset or start default.

## Architecture

```mermaid
flowchart TD
    R[POST /decide] --> V[Strict JSON and event validation]
    V --> S[Session registry]
    S --> Q[One ordered actor per session]
    Q --> C[Duplicate response cache and gap timeout]
    C --> E{Event type}
    E -->|Start or update| N[English compiler: API or local parser]
    N --> A[Validated AST and atomic ruleset replacement]
    E -->|Money| L[Ledger prechecks and feature snapshot]
    A --> L
    L --> I[Deterministic rule interpreter]
    I --> P[Capacity, freeze, staged balance deltas]
    E -->|Verdict or other| H[History and hold resolution]
    P --> J[Optional SQLite journal]
    H --> J
    N --> J
    J --> O[Cache exact response and advance seq]
```

- `app/schema.py`: all 15 schemas, exact JSON types, nullable/optional fields, normalized contractual payload.
- `app/session.py`: session actors, ordered buffering, shared duplicate futures, ledger, capacity, freeze, verdicts and exact cache.
- `app/features.py`: eight built-ins and all 49 historical features, indexed by the exact grouping key. Current-event inclusion is explicit.
- `app/evaluator.py`: recursive AST interpreter, strict comparisons, deterministic order, full referenced-fact union, isolated `OutcomePolicy`.
- `app/compiler.py`: outcome extraction, deterministic fallback, compact official registry, bounded API batches, literal/AST checks and exact-text cache.
- `app/journal.py`: optional WAL journal; event, original response and compiled AST committed together. Recovery replays stored ASTs, not English.
- `app/main.py`: FastAPI HTTP adapter. No frontend, auth requirement, debug endpoint or external dependency on ordinary decisions.

## Evidence

- 520 automated tests passed locally, no skipped tests in that run.
- Official Night 0: 7/7 deliveries, 40 graded field/status checks; true out-of-order wave [4,3].
- 49/49 historical feature names and 8/8 built-in facts exercised. Tests include exact time-window endpoints, distinct values, history after updates, missing keys and randomized reference scans.
- 78 independently authored English/AST cases (regression corpus, not a held-out hidden distribution), plus official example rules. A failure found during local testing was corrected.
- 300-event randomized ledger reconciliation, 30 concurrent withdrawals with exact seq-dependent results, separate nights, gaps, duplicates, invalid repairs, compilation failure, and journal recovery.
- Actual TCP HTTP benchmark, 372 successful requests per mode, three concurrent nights and 30 simultaneous money requests per night. Local max money latency: 641.87 ms memory; 987.76 ms SQLite. No live provider calls in these runs.
- Forced process-kill recovery passed: original HOLD cached, internal recipient credited once, subsequent balance correct.

Details and reproducible evidence: `docs/TEST_REPORT.md`, `docs/practice-local.txt`, `docs/benchmark-memory.json`, `docs/benchmark-sqlite.json`, `docs/restart-smoke.json`.

## Known limitations and deployment gates

Organizer Discord clarifications supplied on December 10, 2026: strictest matched decision wins (DECLINE > HOLD > APPROVE); only winning-decision rules contribute reasons; omit NONE when substantive winning reasons exist; duplicate identity ignores received_at (which remains required and validated). All matched rule IDs and referenced facts remain unchanged. Stable reason deduplication remains an implementation assumption. See `docs/ASSUMPTIONS.md` and `docs/ORGANIZER_CLARIFICATIONS.md`. Use a fresh test/evaluation database for this revision; old journals with different cached mixed-rule responses may fail replay verification. Do not reset an active evaluation database.

The English parser is not a complete proof of semantic compilation for arbitrary paraphrases. The live provider has not been tested because credentials are absent; its shape/guardrail protocol was tested with mocks. Local tests do not predict official hidden scores. Docker build, clean dependency installation in a new environment, public HTTPS, and 48-hour uptime were not verified here. No repository was published or deployment performed. A writable persistent volume is needed for journal recovery, and only one worker/replica may use it. Keep the service unchanged after lock.

See `docs/SPEC_COVERAGE.md`, `docs/DEPLOYMENT.md`, and `docs/VIDEO.md` for traceability, deployment and submission/video guidance.
