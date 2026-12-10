# Organizer clarifications — December 10, 2026

Source: Discord update supplied verbatim by the participant in chat; not independently retrieved from Discord. This addendum supersedes the conflicting provisional policies in the original master prompt and earlier assumptions. The original official PDFs and fixture are unchanged.

1. Several matched rules: the rule engine chooses the strictest decision among matched rules: DECLINE > HOLD > APPROVE.
2. reason_codes contains reasons only from matched rules whose decision is the winning rule-engine decision, not from every matched rule.
3. A duplicate has the same session_id, seq, and payload, except that received_at may differ.
4. When there are multiple reason codes including NONE, omit NONE.

## Implementation

- `app/evaluator.py`: filter reasons by winning decision first, then stable deduplication and NONE removal. Strictest outcome already implemented. Preserve all evaluated matched IDs, fact union, stop semantics and ledger overrides. Duplicate reason deduplication remains an assumption not explicitly addressed by the update.
- `app/session.py`: remove only top-level received_at from normalized identity. Required timestamp validation and original journal/history event remain unchanged. Applies to pending, cached 200/422 and recovered events. Other contractual changes still mismatch; skipped sequences still stale.
- `tests/test_clarifications.py`: independent outcome and HTTP/ledger/restart checks. Existing tests updated to replace explicitly superseded expectations, not to weaken assertions. Real restart smoke retries with altered received_at.

## Upgrade

Replace only the files in the clarification patch or use the full updated archive. Restart before submission lock. Use a fresh database if running a previous test version with mixed-outcome decisions; the old journal may contain responses incompatible with the new policy and fail replay verification. Never delete or migrate an active evaluation journal or deploy after lock. No provider or hosting configuration was changed.
