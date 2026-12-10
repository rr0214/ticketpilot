# ADR 0013: Executor v1, exactly-once execution of approved actions in plain code

- Status: Proposed (decision-log row added to the source-of-truth doc 2026-12-10; Accepted once Rebecca confirms)
- Date: 2026-12-10
- Builds on: ADR 0004 (agents propose, humans approve), ADR 0006 (trust layer), ADR 0011 (orchestrator)
- Closes governance gap: "durable execution and recovery"

## Decision
1. **The executor is deterministic code with no model** (`executor/`). It only runs proposals the approval gate marked
   `approved`, and only action types it has a handler for (v1: `refund`). Approve and execute stay separate steps.
2. **Exactly-once = at-least-once retries + an idempotent receiver.** Each action follows claim, check, pay, record:
   - **Claim** (one transaction): lock the approved row, write `action_executions = in_progress` with a 60 s lease,
     audit `execute_start`. This write-ahead record exists before any money moves.
   - **Check** (code): recompute approvals from `action_approvals` (two different humans above $5,000, POL-010),
     re-check that params match the approved amount and currency, re-read the kill switches.
   - **Pay**: call Ledgerly with `Idempotency-Key` = the proposal's key. Ledgerly commits on its own connection.
   - **Record** (one transaction): execution `succeeded`, proposal `executed`, audit `execute`.
3. **Kill switches**: one global, one per action type (`kill_switches` table). Checked at claim and again right before
   paying. Anyone (human or system) can engage one with a reason; only a named `human:` can release it (DB trigger).
   Every flip writes an audit row. A circuit breaker engages the action type's switch after 3 Ledgerly errors in a row.
4. **The database refuses shortcuts**: a proposal can become `executed` only from `approved` and only with a matching
   succeeded execution record; finished executions cannot be edited or deleted; one idempotency key can only ever
   create one ledger row (unique index on `payments.idempotency_key`).

## Why (measured, `make test-executor`, 15 tests, no model calls)
- **Kill -9 after Ledgerly paid and before we recorded it, then resume:** the ledger shows the $480 refund for tkt_0007
  (`py_000178`) exactly once. Run 1 is killed with SIGKILL after the refund is written; the proposal is still
  `approved` and the execution `in_progress` (the dangerous window). A second worker sees a live lease and does
  nothing. After the lease expires, run 2 pays again with the same key, Ledgerly answers with the refund it already
  made (`replayed = true`), and the record catches up: attempts 2, audit `approve, execute_start, execute_start,
  execute` (`tests/executor/test_exactly_once.py`).
- **Control experiment:** without a stable key, a $100 partial refund retried twice moves $200
  (`test_control_without_the_key_a_retry_double_pays`). The key is what makes a retry safe.
- **4 executors racing on one approved action:** 1 refund, 1 attempt (row lock with `SKIP LOCKED` + lease).
- **A $6,000 refund wrongly labeled "one specialist" is approved by the gate but refused by the executor** (POL-010
  re-applied at payment time, `money_moved = false`).
- **Cost: $0 per execution, ~15 ms in-process.** No tokens: nothing for an attacker to talk to after approval.

## Alternative rejected
- **A workflow engine (Temporal, AWS Step Functions) now.** It gives durable retries and timers out of the box, but
  it is a second system to run, and its exactly-once still depends on the payment provider honoring idempotency keys.
  At one worker and a handful of actions a day, a Postgres table + lease + key is the simplest design that meets the
  bar. Revisit with more than one action type that takes minutes (webhook replay), or when tickets arrive by queue.
- **Executing inside the approval transaction.** Simpler, but a crash after the provider call would roll back our
  record while the money stays moved, and approval latency would include the payment API.
- **A transactional outbox with a separate relay.** Same guarantee, one more moving part; our `action_executions`
  row already plays the outbox role.

## Tradeoffs and revisit
- An engaged kill switch also freezes reconciliation of an interrupted action (it stays `in_progress` until release).
  That is deliberate: "stop" means stop.
- v1 executes refunds only. Credits, plan changes, cancellations and webhook replays stay "approved, carried out by a
  person" until each gets a handler and its own failure tests.
- Ledgerly is a mock that lives in the same database (its own connection). A real provider swap changes
  `executor/ledgerly.py` only.
