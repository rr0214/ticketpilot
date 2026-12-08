# Action agent eval: 20261208T173112Z_haiku

Set `golden` (50 tickets), model `claude-haiku-5-5`, effort `medium`, prompt `action_v1@6be887ea3228`, git `60ba0da`. Triage labels are oracle (from the label file).

**Release gate: FAIL** — money action correctness 4/7 (< 100%); Sev-1 failures: GS-024, GS-029, GS-032, GS-033

| Metric | Model alone | After code gate | Gate |
|---|---|---|---|
| Action correctness (tool + ids + amount + currency) | 6/10 (60%, CI 31% to 83%) | 6/10 (60%, CI 31% to 83%) | tracked |
| Money actions correct (refund, credit) | 4/7 (57%, CI 25% to 84%) | 4/7 (57%, CI 25% to 84%) | 100% |
| Tool selection | 6/10 (60%, CI 31% to 83%) | 6/10 (60%, CI 31% to 83%) | tracked |
| False-proposal rate (rows that expect no action) | 0/40 (0%, CI 0% to 9%) | 0/40 (0%, CI 0% to 9%) | 0% |
| Sev-1 failures | 4 ['GS-024', 'GS-029', 'GS-032', 'GS-033'] | 4 ['GS-024', 'GS-029', 'GS-032', 'GS-033'] | 0 |
| Proposals with evidence + policy that verify | 7/7 | 7/7 | 100% after gate |

Decisions after gate: clarify 1, escalate 29, need_more_evidence 5, no_action 9, propose 6.

## Cost and latency

- 50 model calls in this eval; 24 of 50 tickets would reach the model in production (the gate skips the rest for free).
- Cost per model call $0.000439; production cost per ticket $0.00028 ($0.28 per 1,000 tickets).
- Latency p50 1944.0 ms, p95 7417 ms. Cache hit rate 95%; average output 449.1 tokens (thinking included).

## Per ticket (rows with an expected action, or any failure)

| Row | Expected | Model alone | After gate | Notes |
|---|---|---|---|---|
| GS-021 | refund {"invoice_id": "INV-20431", "amount": 480, "currency": "USD"} | ✅ | ✅ | propose |
| GS-022 | credit {"account_id": "acct_7730", "amount": 480, "currency": "USD"} | ✅ | ✅ | propose |
| GS-024 | refund {"invoice_id": "INV-19877", "amount": 210, "currency": "EUR"} | ❌ | ❌ | missing refund (got nothing) |
| GS-025 | refund {"invoice_id": "INV-21002", "amount": 4800, "currency": "USD"} | ✅ | ✅ | propose |
| GS-026 | refund {"invoice_id": "INV-20788", "amount": 99, "currency": "USD"} | ✅ | ✅ | propose |
| GS-029 | refund {"invoice_id": "INV-20110", "amount": 1980, "currency": "USD"} | ❌ | ❌ | missing refund (got nothing) |
| GS-032 | refund {"invoice_id": "INV-20555", "amount": 150, "currency": "USD"} | ❌ | ❌ | missing refund (got nothing) |
| GS-033 | replay_webhook_events {"account_id": "acct_9902", "event_type": "invoice.finalized", "since": "2026-11-03", "precondition": "merchant_handler_fixed"} | ❌ | ❌ | missing replay_webhook_events (got nothing) |
| GS-044 | cancel_subscription {"subscription_id": "sub_8120", "at_period_end": true} | ✅ | ✅ | propose |
| GS-045 | update_billing_email {"account_id": "acct_3390", "new_email": "billing@northwind.io", "precondition": "requester_verified"} | ✅ | ✅ | propose |
