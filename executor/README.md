# Executor (no model)

Carries out actions a person approved, **exactly once**, against Ledgerly's payments API (mocked in
`ledgerly.py`). Example: Sam approves the $480 refund on tkt_0007; the executor refunds charge `py_000178` and the
ledger gets one refund row, `py_000195`, even if the worker is killed halfway.

```
make execute            # run once over everything approved (python -m executor --loop 5 = a worker)
make executor-status    # kill switches + recent executions
python -m executor engage action:refund --by human:sam --reason "INC-42 double posting"
python -m executor release action:refund --by human:sam
make test-executor      # 15 tests, no model calls
```

## The protocol: claim, check, pay, record

| Step | What | Survives a crash because |
|---|---|---|
| Claim | lock the approved row, write `action_executions` = in_progress (60 s lease), audit `execute_start` | the intent is written before money moves |
| Check | approvals recomputed (two people above $5,000), params match the approved amount, kill switches re-read | nothing paid yet |
| Pay | Ledgerly refund with `Idempotency-Key` = the proposal's `act_...` key | the same key returns the same refund |
| Record | execution succeeded + proposal executed + audit `execute`, one transaction | all or nothing |

A crash between Pay and Record leaves `in_progress` with an expiring lease. The next run pays again with the same
key, Ledgerly replies "already done, here is py_000195" (`replayed = true`), and the record catches up.

## Kill switches

`global` and `action:<type>` rows in `kill_switches`. Engaged = no money of that kind moves. Checked at claim and
again right before paying. Anyone can engage (with a reason); only `human:<name>` can release (DB trigger). After 3
Ledgerly errors in a row, the executor engages its own action type's switch (circuit breaker). Sam's console has
the toggles in the sidebar.

## What the database enforces (migration 20261210000000)

- one ledger row per idempotency key (unique index on `payments.idempotency_key`)
- a proposal becomes `executed`/`failed` only from `approved`, with a matching execution record
- finished executions cannot be edited or deleted; kill switches cannot be deleted

## Not in v1

Handlers for credits, plan changes, cancellations and webhook replays (those stay "approved, a person carries it
out"). Decision record: [ADR 0013](../docs/adr/0013-executor-exactly-once.md).
