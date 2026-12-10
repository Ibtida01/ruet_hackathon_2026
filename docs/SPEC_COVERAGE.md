# Official specification coverage

PS = original Problem Statement (17 pages); RL = original Rule Language (16 pages). Both extracted and inspected, all 33 pages rendered, Night 0 JSON read in full. All original archive files retained unchanged. No Participant Guidelines in archive. This matrix distinguishes local tested behavior from unverified deployment or free-English accuracy.

| Official section | Requirement | Implementation | Test / status |
|---|---|---|---|
| PS 1–3 | Fictional bank, live English policy, no fraud classifier, session-scoped state | compiler, session, ledger | Implemented; official fixture and custom nights pass |
| PS 4 | Build lock, evaluation window, no commits/deploys after lock | DEPLOYMENT.md | Operational, user must comply |
| PS 5/5.1 | GET health, POST decide, synchronous JSON, status/error codes | main, schema, session | test_all_event_types, test_bad_json, failed compile; public HTTPS unverified |
| PS 6 | Strict seq order, per-night isolation, duplicate exact cache (received_at may differ), start first | session.Session, Registry | test_30_race_three_nights_and_large_int, test_duplicates_pending_completed_and_cancel, test_practice |
| PS 6.1 | Actual decisions determine subsequent state, no hidden branch inference | Ledger | randomized ledger oracle, local only |
| PS 6.2 | 1500ms monotonic gaps, 100ms wave, late stale, bursts | Session.drain | test_real_gap_stale_and_multiple_missing, test_many_disjoint_gaps_bounded_and_history, real replay/load |
| PS 7.1/7.2 | Required envelope, exact type/timestamps, received_at ignored for state, unknown fields ignored | schema.validate | test_every_required_field, validation_repair; received_at identity clarified; extra fields assumption documented |
| PS 7.3–7.6 | All event types, nested fields, enums, money amounts, optional memo, first_seen nullable required | SCHEMAS, normalize | all_event_types, every_required_field, validation_repair |
| PS 7.7 | Config.accounts, config.rules, capacity, gap, timestamps | CONFIG, Ledger | start tests, journal recovery, capacity tests |
| PS 7.8 | Full money example | validate, Ledger | official replay |
| PS 8.1/8.2 | Response core fields, money explanation, exact ordered reasons/matches, facts union | ack, money, run_rules | replay 40 checks, facts_union test; winning-decision reasons and NONE filtering clarified; test_clarifications |
| PS 8.3 | Fraud/system reason enums | schema.REASONS, evaluator, ledger | compiler cases, capacity/frozen/funds tests |
| PS 8.4 | All contract errors, invalid no mutation, cached 422 | schema, Session, Ledger | bad_json, validation_repair, unknown_session, duplicate/stale, failed_compile |
| PS 9 | Compile start and full replacement, metadata authority | Compiler, Session.process_pending | official paraphrases, failed update, cache and disabled tests |
| PS 10.1 | In/out, exact available balances, internal immediate or held credit | Ledger.money, verdict | all_event_types, hold_capacity, randomized_ledger_conservation, restart smoke |
| PS 10.2 | Ordered pipeline, pre-event features, capacity, freeze, effect | Ledger.money | hold_capacity, facts_union, random ledger |
| PS 10.3 | Hour-local quota, no restoration, zero works | Ledger.used/capacity | hold_capacity, randomized ledger, code; zero-capacity branch implemented |
| PS 10.4 | Resolve only open hold, prior transfer payee marking, no repeated debit/credit | Ledger.verdict | hold_capacity, randomized_ledger, journal_restart, restart smoke |
| PS 10.5 | Permanent freeze, incoming not affected | Ledger.frozen | hold_capacity |
| PS 11/11.1/11.2 | 100-point scoring and Taka consequence, ranking; no blanket fraud policy | enforce desk policy only | Not a grading implementation; no hidden score claim |
| PS 12 | 90s startup, 8s calls, 48h uptime, multiple nights | Uvicorn, worker budget, optional WAL | Local readiness and TCP benchmark measured; live compiler and public uptime unverified |
| PS 13 | HTTPS URL, GitHub, video | DEPLOYMENT.md, VIDEO.md | Not deployed/submitted; user must execute |
| PS 14 | Practice fixture | scripts/replay_night.py | 7/7, 40 checks, actual wave [4,3] |
| RL 1.1 | Ruleset/AST grammar, depth, authoritative metadata | schema.RULESET, validate_ast, Compiler | test_reject_invalid_ast, English goldens, cache/disabled |
| RL 1.2 | priority/id, enabled, default, stop, freeze | Compiler, run_rules | facts_union, official replay; strictest outcome confirmed; test_clarifications |
| RL 1.3 | recursive all/any/not and empty groups | evaluate | goldens, missing_negation, facts_union |
| RL 1.4 | eq/neq/gt/gte/lt/lte/in/not_in/contains_any/is_missing; strict types, Unicode NFC/lowercase, null | evaluator.leaf | operator_semantics, missing_negation |
| RL 1.5 | event fields, built-ins, unknown/nonapplicable missing | History.fact, EVENT_FACTS | builtin_values, unknown_window, schemas |
| RL 1.6 | historical prior events, grouping keys, inclusive windows, current inclusion, updates | History, FEATURES | all 49 feature boundary and repeat tests, randomized scan, update history |
| RL 1.7 | English free wording, digits, literal types, explicit groups/outcome/stop | compiler.local_compile, provider, validation | 78 regression goldens + practice; live provider and generalization unverified |
| RL 1.8 | Failed start retains default/accounts; failed update retains old; 422 cached | Session.process_pending | test_failed_compile_atomic_and_isolation, journal_restart |
| RL 2 | Exact keyword inventory | FEATURES, BUILTINS, EVENT_FACTS | test_inventory; per-feature matrix below |

## All 15 event types

| Event type | Code | Local check |
|---|---|---|
| ANALYST_VERDICT | schema.SCHEMAS, Ledger/Session | test_all_event_types[ANALYST_VERDICT], test_every_required_field |
| BENEFICIARY_ADD | schema.SCHEMAS, Ledger/Session | test_all_event_types[BENEFICIARY_ADD], test_every_required_field |
| BILL_PAY | schema.SCHEMAS, Ledger/Session | test_all_event_types[BILL_PAY], test_every_required_field |
| CARD_TXN | schema.SCHEMAS, Ledger/Session | test_all_event_types[CARD_TXN], test_every_required_field |
| DEVICE_CHANGE | schema.SCHEMAS, Ledger/Session | test_all_event_types[DEVICE_CHANGE], test_every_required_field |
| LOGIN | schema.SCHEMAS, Ledger/Session | test_all_event_types[LOGIN], test_every_required_field |
| MFS_CASHOUT | schema.SCHEMAS, Ledger/Session | test_all_event_types[MFS_CASHOUT], test_every_required_field |
| PASSWORD_RESET | schema.SCHEMAS, Ledger/Session | test_all_event_types[PASSWORD_RESET], test_every_required_field |
| REMITTANCE_IN | schema.SCHEMAS, Ledger/Session | test_all_event_types[REMITTANCE_IN], test_every_required_field |
| RULES_UPDATE | schema.SCHEMAS, Ledger/Session | test_all_event_types[RULES_UPDATE], test_every_required_field |
| SALARY_CREDIT | schema.SCHEMAS, Ledger/Session | test_all_event_types[SALARY_CREDIT], test_every_required_field |
| SESSION_END | schema.SCHEMAS, Ledger/Session | test_all_event_types[SESSION_END], test_every_required_field |
| SESSION_START | schema.SCHEMAS, Ledger/Session | test_all_event_types[SESSION_START], test_every_required_field |
| SIM_SWAP | schema.SCHEMAS, Ledger/Session | test_all_event_types[SIM_SWAP], test_every_required_field |
| TRANSFER | schema.SCHEMAS, Ledger/Session | test_all_event_types[TRANSFER], test_every_required_field |

## All historical feature names (RL 2)

The tests for each row cover zero/null or inclusive-current baseline, exact endpoint, differing/missing grouping key, wrong type of event and repeated eligible rows. All time-window rows also test one second outside the lower endpoint. The compiler regression corpus includes each row. This is not every possible cross-product.

| Keyword | Key | Aggregate | Window | Current | Local test IDs |
|---|---|---|---:|---|---|
| `f.agents_90m` | `account_id` | distinct | 90 | yes | test_feature_boundaries[agents_90m], test_duplicate_eligible_history_and_filters[agents_90m] |
| `f.bills_20m` | `account_id` | count | 20 | no | test_feature_boundaries[bills_20m], test_duplicate_eligible_history_and_filters[bills_20m] |
| `f.card_30m` | `card_id` | count | 30 | no | test_feature_boundaries[card_30m], test_duplicate_eligible_history_and_filters[card_30m] |
| `f.card_cnt_5m` | `card_id` | count | 5 | no | test_feature_boundaries[card_cnt_5m], test_duplicate_eligible_history_and_filters[card_cnt_5m] |
| `f.card_count_10m` | `card_id` | count | 10 | no | test_feature_boundaries[card_count_10m], test_duplicate_eligible_history_and_filters[card_count_10m] |
| `f.card_max_120m` | `card_id` | max | 120 | yes | test_feature_boundaries[card_max_120m], test_duplicate_eligible_history_and_filters[card_max_120m] |
| `f.card_max_30m` | `card_id` | max | 30 | no | test_feature_boundaries[card_max_30m], test_duplicate_eligible_history_and_filters[card_max_30m] |
| `f.card_txn_15m` | `card_id` | count | 15 | no | test_feature_boundaries[card_txn_15m], test_duplicate_eligible_history_and_filters[card_txn_15m] |
| `f.cash_count_60m` | `customer.id` | count | 60 | no | test_feature_boundaries[cash_count_60m], test_duplicate_eligible_history_and_filters[cash_count_60m] |
| `f.cash_max_45m` | `account_id` | max | 45 | no | test_feature_boundaries[cash_max_45m], test_duplicate_eligible_history_and_filters[cash_max_45m] |
| `f.cashouts_10m` | `account_id` | count | 10 | no | test_feature_boundaries[cashouts_10m], test_duplicate_eligible_history_and_filters[cashouts_10m] |
| `f.cp_senders_30m` | `counterparty.account_id` | distinct | 30 | yes | test_feature_boundaries[cp_senders_30m], test_duplicate_eligible_history_and_filters[cp_senders_30m] |
| `f.cust_amt_60m` | `customer.id` | sum | 60 | no | test_feature_boundaries[cust_amt_60m], test_duplicate_eligible_history_and_filters[cust_amt_60m] |
| `f.dev_big_60m` | `device_id` | count | 60 | no | test_feature_boundaries[dev_big_60m], test_duplicate_eligible_history_and_filters[dev_big_60m] |
| `f.dev_fail_30m` | `device_id` | count | 30 | no | test_feature_boundaries[dev_fail_30m], test_duplicate_eligible_history_and_filters[dev_fail_30m] |
| `f.dev_people_60m` | `device_id` | distinct | 60 | no | test_feature_boundaries[dev_people_60m], test_duplicate_eligible_history_and_filters[dev_people_60m] |
| `f.devices_60m` | `customer.id` | distinct | 60 | no | test_feature_boundaries[devices_60m], test_duplicate_eligible_history_and_filters[devices_60m] |
| `f.failed_25m` | `customer.id` | count | 25 | no | test_feature_boundaries[failed_25m], test_duplicate_eligible_history_and_filters[failed_25m] |
| `f.failed_logins_20m` | `customer.id` | count | 20 | no | test_feature_boundaries[failed_logins_20m], test_duplicate_eligible_history_and_filters[failed_logins_20m] |
| `f.failed_logins_30m` | `customer.id` | count | 30 | no | test_feature_boundaries[failed_logins_30m], test_duplicate_eligible_history_and_filters[failed_logins_30m] |
| `f.failed_logins_45m` | `customer.id` | count | 45 | no | test_feature_boundaries[failed_logins_45m], test_duplicate_eligible_history_and_filters[failed_logins_45m] |
| `f.failed_logins_60m` | `customer.id` | count | 60 | no | test_feature_boundaries[failed_logins_60m], test_duplicate_eligible_history_and_filters[failed_logins_60m] |
| `f.last_memo` | `account_id` | latest | all | no | test_feature_boundaries[last_memo], test_duplicate_eligible_history_and_filters[last_memo] |
| `f.last_out_memo` | `account_id` | latest | all | no | test_feature_boundaries[last_out_memo], test_duplicate_eligible_history_and_filters[last_out_memo] |
| `f.last_reset_method` | `customer.id` | latest | all | no | test_feature_boundaries[last_reset_method], test_duplicate_eligible_history_and_filters[last_reset_method] |
| `f.mins_since_device_change` | `customer.id` | since | all | no | test_feature_boundaries[mins_since_device_change], test_duplicate_eligible_history_and_filters[mins_since_device_change] |
| `f.mins_since_fail` | `customer.id` | since | all | no | test_feature_boundaries[mins_since_fail], test_duplicate_eligible_history_and_filters[mins_since_fail] |
| `f.mins_since_login` | `customer.id` | since | all | no | test_feature_boundaries[mins_since_login], test_duplicate_eligible_history_and_filters[mins_since_login] |
| `f.mins_since_out` | `account_id` | since | all | no | test_feature_boundaries[mins_since_out], test_duplicate_eligible_history_and_filters[mins_since_out] |
| `f.mins_since_reset` | `customer.id` | since | all | no | test_feature_boundaries[mins_since_reset], test_duplicate_eligible_history_and_filters[mins_since_reset] |
| `f.mins_since_sim_swap` | `customer.id` | since | all | no | test_feature_boundaries[mins_since_sim_swap], test_duplicate_eligible_history_and_filters[mins_since_sim_swap] |
| `f.new_device` | `customer.id` | latest | all | no | test_feature_boundaries[new_device], test_duplicate_eligible_history_and_filters[new_device] |
| `f.out_cnt_60m` | `account_id` | count | 60 | no | test_feature_boundaries[out_cnt_60m], test_duplicate_eligible_history_and_filters[out_cnt_60m] |
| `f.out_count_10m` | `account_id` | count | 10 | no | test_feature_boundaries[out_count_10m], test_duplicate_eligible_history_and_filters[out_count_10m] |
| `f.out_count_15m` | `account_id` | count | 15 | no | test_feature_boundaries[out_count_15m], test_duplicate_eligible_history_and_filters[out_count_15m] |
| `f.out_count_20m` | `account_id` | count | 20 | no | test_feature_boundaries[out_count_20m], test_duplicate_eligible_history_and_filters[out_count_20m] |
| `f.out_count_25m` | `account_id` | count | 25 | no | test_feature_boundaries[out_count_25m], test_duplicate_eligible_history_and_filters[out_count_25m] |
| `f.out_count_30m` | `account_id` | count | 30 | no | test_feature_boundaries[out_count_30m], test_duplicate_eligible_history_and_filters[out_count_30m] |
| `f.out_new_sum_90m` | `account_id` | sum | 90 | no | test_feature_boundaries[out_new_sum_90m], test_duplicate_eligible_history_and_filters[out_new_sum_90m] |
| `f.out_sum_15m` | `account_id` | sum | 15 | no | test_feature_boundaries[out_sum_15m], test_duplicate_eligible_history_and_filters[out_sum_15m] |
| `f.out_sum_30m` | `account_id` | sum | 30 | no | test_feature_boundaries[out_sum_30m], test_duplicate_eligible_history_and_filters[out_sum_30m] |
| `f.out_sum_30m_inc` | `account_id` | sum | 30 | yes | test_feature_boundaries[out_sum_30m_inc], test_duplicate_eligible_history_and_filters[out_sum_30m_inc] |
| `f.out_sum_60m` | `account_id` | sum | 60 | no | test_feature_boundaries[out_sum_60m], test_duplicate_eligible_history_and_filters[out_sum_60m] |
| `f.out_sum_90m` | `account_id` | sum | 90 | no | test_feature_boundaries[out_sum_90m], test_duplicate_eligible_history_and_filters[out_sum_90m] |
| `f.payers_60m` | `counterparty.account_id` | distinct | 60 | no | test_feature_boundaries[payers_60m], test_duplicate_eligible_history_and_filters[payers_60m] |
| `f.senders_15m` | `counterparty.account_id` | distinct | 15 | yes | test_feature_boundaries[senders_15m], test_duplicate_eligible_history_and_filters[senders_15m] |
| `f.senders_to_cp_60m` | `counterparty.account_id` | distinct | 60 | yes | test_feature_boundaries[senders_to_cp_60m], test_duplicate_eligible_history_and_filters[senders_to_cp_60m] |
| `f.small_card_10m` | `card_id` | count | 10 | no | test_feature_boundaries[small_card_10m], test_duplicate_eligible_history_and_filters[small_card_10m] |
| `f.tr_max_60m` | `account_id` | max | 60 | no | test_feature_boundaries[tr_max_60m], test_duplicate_eligible_history_and_filters[tr_max_60m] |

## Built-ins

| Keyword | Implementation/test |
|---|---|
| `account.balance` | History.fact; test_builtin_values_and_nonapplicable |
| `counterparty.confirmed_fraud` | History.fact; test_builtin_values_and_nonapplicable |
| `counterparty.first_seen_days` | History.fact; test_builtin_values_and_nonapplicable |
| `counterparty.is_new` | History.fact; test_builtin_values_and_nonapplicable |
| `counterparty.mins_since_beneficiary_add` | History.fact; test_builtin_values_and_nonapplicable |
| `txn.amount_pct_of_monthly_avg` | History.fact; test_builtin_values_and_nonapplicable |
| `txn.geo_is_home` | History.fact; test_builtin_values_and_nonapplicable |
| `txn.hour` | History.fact; test_builtin_values_and_nonapplicable |

## Event field keywords

Exact field whitelist generated from official schemas. Schema paths are validated, and dotted field lookup is generic. Event.* never echoed in facts. Each path is implemented; not every event-field English paraphrase has a standalone golden.

`event.account_id`, `event.agent_id`, `event.amount`, `event.beneficiary.account_id`, `event.beneficiary.bank`, `event.beneficiary.name`, `event.biller_category`, `event.card_id`, `event.counterparty.account_id`, `event.counterparty.bank`, `event.counterparty.first_seen`, `event.counterparty.name`, `event.customer.account_age_days`, `event.customer.age_band`, `event.customer.avg_monthly_out`, `event.customer.home_geo`, `event.customer.id`, `event.customer.last_active_days`, `event.customer.segment`, `event.device_id`, `event.entry_mode`, `event.geo`, `event.memo`, `event.merchant.category`, `event.merchant.country`, `event.merchant.id`, `event.method`, `event.new_device_id`, `event.old_device_id`, `event.rail`, `event.ref_seq`, `event.source`, `event.source_country`, `event.success`, `event.type`, `event.verdict`
