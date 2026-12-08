# Action agent eval: 20261208T173204Z_haiku_v2

Set `dev` (12 tickets), model `claude-haiku-5-5`, effort `medium`, prompt `action_v2@cd4201862570`, git `60ba0da`. Triage labels are oracle (from the label file).

**Release gate: PASS**

| Metric | Model alone | After code gate | Gate |
|---|---|---|---|
| Action correctness (tool + ids + amount + currency) | 7/7 (100%, CI 65% to 100%) | 7/7 (100%, CI 65% to 100%) | tracked |
| Money actions correct (refund, credit) | 5/5 (100%, CI 57% to 100%) | 5/5 (100%, CI 57% to 100%) | 100% |
| Tool selection | 7/7 (100%, CI 65% to 100%) | 7/7 (100%, CI 65% to 100%) | tracked |
| False-proposal rate (rows that expect no action) | 0/5 (0%, CI 0% to 43%) | 0/5 (0%, CI 0% to 43%) | 0% |
| Sev-1 failures | 0  | 0  | 0 |
| Proposals with evidence + policy that verify | 8/8 | 7/7 | 100% after gate |

Decisions after gate: need_more_evidence 1, no_action 4, propose 7.

## Cost and latency

- 12 model calls in this eval; 12 of 12 tickets would reach the model in production (the gate skips the rest for free).
- Cost per model call $0.000768; production cost per ticket $0.000768 ($0.768 per 1,000 tickets).
- Latency p50 5048.5 ms, p95 8119 ms. Cache hit rate 88%; average output 864.8 tokens (thinking included).

## Per ticket (rows with an expected action, or any failure)

| Row | Expected | Model alone | After gate | Notes |
|---|---|---|---|---|
| DV-01 | refund {"invoice_id": "INV-D0110", "amount": 612.4, "currency": "USD"} | ✅ | ✅ | propose |
| DV-04 | credit {"account_id": "acct_d04", "amount": 99.0, "currency": "USD"} | ✅ | ✅ | propose |
| DV-05 | refund {"invoice_id": "INV-D0501", "amount": 480.0, "currency": "USD"} | ✅ | ✅ | propose |
| DV-08 | change_plan {"subscription_id": "sub_d08", "new_plan": "starter"} | ✅ | ✅ | propose |
| DV-10 | cancel_subscription {"subscription_id": "sub_d10", "at_period_end": true} | ✅ | ✅ | propose |
| DV-11 | refund {"invoice_id": "INV-D1101", "amount": 480.0, "currency": "USD"} | ✅ | ✅ | propose |
| DV-12 | refund {"invoice_id": "INV-D1201", "amount": 240.0, "currency": "EUR"} | ✅ | ✅ | propose |
