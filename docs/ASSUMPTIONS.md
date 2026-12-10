# Assumptions and isolated policies

Authority: Night_Watch_Problem_Statement.pdf (PS), Night_Watch_Rule_Language.pdf (RL), official Night 0. Participant Guidelines were not present. The master prompt is an implementation mandate, not a substitute for the PDFs.

| Issue | Chosen policy | Location / impact |
|---|---|---|
| PS 8.2 and RL 1.2 do not explicitly define conflicting matched decisions | Strongest severity DECLINE > HOLD > APPROVE. No default contribution when a rule matches. | `evaluator.OutcomePolicy`; HIGH if official hidden rules disagree. Ask organizer immediately. |
| Reasons from multiple rules | Stable deduplication in evaluation order; remove NONE when substantive reason present. | `OutcomePolicy.combine`; HIGH if duplicate reason semantics differ. |
| Stop | Stop only after matching stop=true, not on an unmatched rule. Facts union still includes later enabled rules. | `evaluator.run_rules`; explicit official behavior. |
| Payload identity versus ignored unlisted fields | Canonical structural JSON of normalized contractual fields. Unknown extras ignored at all levels; received_at and optional memo presence preserved. | `schema.validate`, `session.identity`; MEDIUM if grader compares ignored fields. |
| Gap waiting across disjoint losses | A buffered higher seq starts accruing wait on admission. When a missing slot blocks it, wait up to its existing 1500ms deadline; skip contiguous missing seq up to earliest buffered event. A later pending entry does not reset an older deadline. Already-waited events do not wait another 1500ms for every separated hole. | `Session.drain`; MEDIUM. Keeps multi-gap bursts within 8s; official late test is well outside boundary. |
| Timer/arrival boundary | If a missing event is already admitted when worker rechecks, process it in sequence. Otherwise skip and return STALE_SEQ on later admission. | `Session.drain`; edge ambiguity within scheduling tick. |
| Conflicting analyst verdicts | First resolution determines money forever; any later FRAUD on an earlier transfer marks payee, even after LEGIT. Mark never removed. | `Ledger.verdict`; consistent with separate PS 10.4 fraud marking, but conflicting verdict order unspecified. |
| Unknown rule fields | Only RL keyword table event fields usable, despite broad wording in RL 1.5. Unsupported fact is missing. Unknown names omitted from response facts. | `schema.EVENT_FACTS`, `features.History.fact`; MEDIUM if rules reference envelope fields despite table restriction. |
| Unsupported feature names/windows | No aliases; local compiler uses unknown.* when recognized unsupported. Provider must return unknown.* for undefined meaning. | `compiler.identify`, `validate_translation`; risk if free wording misidentified. |
| Schema | Exact type checks, required/null distinctions, actual calendar/time, positive seq/amount, nonnegative meaningful counts/balance/capacity; owner must match. Ruleset normalized according to documented structure. No ID prefix or fixed geo checks. | `schema`, `Ledger.validate_account`; validation precedence arbitrary for multiply-invalid payloads (official tests have one issue). |
| Start configuration field | `config.rules`, not `config.ruleset`; authoritative PS 7.7 and fixture. | `schema.CONFIG`. |
| Events after end | Official SESSION_END last seq. Keep session and completed responses through evaluation; no eviction; no additional prohibition for hypothetical higher seq after end. | `Session`, `Registry`; storage grows with processed events. |
| Session restart | Default in-memory; optional SQLite WAL journal with durable volume. Single worker/instance mandatory. Completed events only; pending requests not persisted. Recovery replays stored ASTs, rejects mismatch. | `journal`, `Registry`; no distributed replication, no guaranteed HA. |
| Unexpected application/storage failure | Fail visibly with 500 and fence affected session, not fabricate approvals. Earlier cached responses remain usable. | `Session.drain`; real faults lose official checks. Durable restart recovers committed rows only. |
| Rule compile time | 5.5s overall worker budget, 4.8s default API batch time, 7.3s admission-relative cutoff. API failure falls back locally; unresolved start/update returns 422. | `Compiler`, `Session.process_pending`; hidden API latency and semantic accuracy remain HIGH risks. |
| Source of time | Event ts local time for all financial/feature computations; monotonic server time for gap and latency only. | `features`, `session`. |
| Participant conduct/submission video | Guidelines absent; no invented format, submission URL, organizer account or video length. | User must verify guidelines before submission. |

No hidden grader access, scenario-specific IDs, hardcoded practice outputs, or independent fraud heuristics are used by the service. Only test code reads the fixture's expected responses.
