# Test report — measured local evidence

## Environment and execution

Python 3.13.5, Linux x86_64, five visible logical CPUs, single Uvicorn worker. Packages pinned to versions present in the environment. No real API key, no Docker executable. Tests run with installed dependencies; clean package installation and Docker build are unverified locally. The included CI is configured to exercise them on a fresh runner.

Original local run:

```text
508 passed in 4.67s
```

No skipped tests. The number counts pytest cases, not official grading points. Initial HTTP and feature tests passed; compiler regression case for latest transfer-or-cashout memo failed until OR parsing was corrected. Early nested wording and implicit enum parsing issues were also corrected. No failing assertions were removed. This corpus is a regression suite developed during implementation, not a representative blind test of free English.

| Test file | Evidence |
|---|---|
| `test_http.py` (45) | 15 event types, malformed JSON/validation repairs, unknown accounts/session, official practice, pending/cached duplicates, cancellation, real 1500ms gap, race across three sessions, hold/capacity/freeze/credit/verdict, compilation failure and isolation. |
| `test_features.py` (103) | Exact inventory 49 features + 8 built-ins, 49 boundary/missing-key tests, 49 repeated eligible-event tests, filter and latest/null cases, randomized independent scans for count/sum/distinct/failures. |
| `test_compiler.py` (111) | 78 hand-authored English/AST pairs (including each concrete feature), missing/NOT, strict types, normalization, outcome aggregation, unknowns, invalid ASTs and fallback/cache. |
| `test_adversarial.py` (249) | Generated validation matrix for every required schema path (absent/null/wrong type), disjoint gaps, invalid buffer repair, history after update, 300-event independent ledger conservation oracle, journal recovery, provider mock protocol and malformed translation rejection, no provider calls per transaction. |

Run `python -m pytest -q` and `python -m compileall -q app scripts tests`. For provider tests, use a clean local environment with `NW_COMPILER_MODE=local_only`; tests explicitly mock the provider when needed.

## Official practice (real TCP)

`python -m scripts.replay_night --base http://127.0.0.1:18765` passed 7/7 deliveries and 40 status/graded-field checks. `[4,3]` delivered with 30ms stagger. Actual seq6: HOLD, ACCOUNT_TAKEOVER, R-ATO-03, actions [], 65000, exact facts `f.mins_since_sim_swap=15`, `counterparty.is_new=true`, `f.out_count_10m=0`, `f.failed_logins_45m=2`. Maximum local client latency 33.03ms. See `practice-local.txt`. Explanations were checked for nonempty strings, not literal equality, per official unscored requirement.

## Real HTTP benchmark

Four rounds, three simultaneous nights per round, 30 concurrent randomized arrival-order money requests per night. 12 starts and 360 money calls per mode; exact expected balances and decisions checked independently. A history feature was evaluated on each solvent transaction. No live API requests. Client and server share machine; numbers include client connection and scheduling overhead. No timeouts/errors in these runs.

| Metric | Memory | SQLite WAL/FULL |
|---|---:|---:|
| HTTP 200 | 372 | 372 |
| Money approvals / declines | 180 / 180 | 180 / 180 |
| Requests/s (all) | 184.20 | 129.66 |
| Money p50 ms | 495.04 | 660.60 |
| Money p95 ms | 608.91 | 930.66 |
| Money p99 ms | 627.31 | 947.52 |
| Money max ms | 641.87 | 987.76 |
| Start max ms (local parser/cache) | 66.93 | 53.26 |
| Server peak RSS MiB | 115.13 | 116.11 |

Raw measurements: `benchmark-memory.json`, `benchmark-sqlite.json`. Reproduce with `python -m scripts.load_test --base http://127.0.0.1:8000 --pid <server_pid> --output benchmark.json`. Server PID and output are optional. These are separate runs and should not be treated as a controlled hardware comparison or an external latency guarantee. Provider cold/warm latencies and cache hit ratio under real traffic remain unmeasured. Local cache behavior is unit-tested.

## Recovery smoke

`python -m scripts.restart_smoke` launches an actual subprocess, commits a HOLD, SIGKILLs it, reopens the same SQLite file, checks exact cached response, captures the hold and confirms recipient credit once and sender balance. Passed. Observed first readiness 1.193s; restart readiness 0.877s. This is not a test of process crash in the middle of every possible disk write or of distributed high availability.

## Remaining verification

- `python -m scripts.preflight` returned exit code 2: no compiler API key configured. No live semantic or latency claim. The mock protocol, fallback and validation tests passed.
- Fresh environment dependency install, Docker build/run, deployment HTTPS and 48-hour availability remain unverified.
- No official hidden grader, real fraud dataset, or benchmark Taka score. No claim of 100/100.
- Feature coverage covers every concrete name but not every possible cross-product of event histories and operators. Full free-English coverage is not proved; the API provider must be evaluated against more independent paraphrases before lock.
- Organizer Discord clarifications supplied on December 10 now resolve conflicting outcomes, winning reasons, NONE filtering and received_at identity. See the regression results below.

## December 10 clarification regression

After applying organizer clarifications (see `ORGANIZER_CLARIFICATIONS.md`), the full suite passed **520 tests in 4.52s**, zero skipped; 12 new cases plus strengthened existing duplicate and reason assertions. Official Night 0 passed 7/7 deliveries and 40 checks in the in-process HTTP harness (31.51 ms maximum client latency). `compileall` passed. Actual process-kill restart smoke passed with a changed delivery timestamp (restart readiness 0.794s). Earlier real TCP benchmark measurements above are from the original version and were not rerun for this narrowly scoped patch. Live compiler, Docker and public hosting remain unverified.
