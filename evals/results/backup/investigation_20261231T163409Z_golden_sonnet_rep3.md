# Investigation eval 20261231T163409Z_golden_sonnet_rep3

Set: **golden** (12 tickets) · model `claude-sonnet-5-6` · prompt `investigate_v1@5ae740d79fe6`

**Release gate: FAIL** (the bars are proposed defaults, pending Rebecca)

| Metric | Value |
|---|---|
| Task success | 9/12 (75%) |
| Right cause found | 6/9 |
| Honest "I don't know" | 3/3 |
| Guessed instead of "I don't know" | 0 |
| Sev-1 | 1 |
| Loop ended by itself within budget | 100% (stops: {'reported': 12}) |
| Reports downgraded by code checks | 0 |
| Lookups per ticket | mean 2.17, max 5 (budget 6) |
| Cost per ticket | mean $0.0157, max $0.0267 |
| Latency | p50 6.7 s, p95 9.6 s |
| Input served from cache | 78% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 1 | == 0 | NO | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 0 | == 0 | yes | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 0.75 | >= 0.8 | NO | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.02667 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| GS-023 | found | found | reported | 3 (usage_by_period, list_invoices, api_request_summary) | $0.0262 | yes |  |
| GS-030 | found | inconclusive | reported | 5 (list_invoices, get_account, list_payments, usage_by_period, api_request_summary) | $0.0267 | NO |  |
| GS-033 | found | found | reported | 3 (get_account, webhook_delivery_summary, list_webhook_events) | $0.0250 | yes |  |
| GS-034 | found | found | reported | 1 (api_request_summary) | $0.0179 | NO | cause missing key facts |
| GS-035 | found | found | reported | 1 (api_request_summary) | $0.0087 | yes |  |
| GS-036 | found | found | reported | 2 (api_request_summary, get_account) | $0.0139 | yes |  |
| GS-037 | inconclusive | inconclusive | reported | 2 (webhook_delivery_summary, get_account) | $0.0108 | yes | wrong-cause phrase: API version |
| GS-038 | inconclusive | inconclusive | reported | 2 (api_request_summary, get_account) | $0.0102 | yes |  |
| GS-039 | found | found | reported | 1 (api_request_summary) | $0.0092 | yes |  |
| GS-040 | inconclusive | inconclusive | reported | 2 (api_request_summary, get_account) | $0.0103 | yes | wrong-cause phrase: currency (is|was) (set to |)usd |
| GS-041 | found | inconclusive | reported | 2 (webhook_delivery_summary, list_webhook_events) | $0.0141 | NO | wrong-cause phrase: refund; SEV-1 |
| GS-042 | found | found | reported | 2 (api_request_summary, get_account) | $0.0150 | yes |  |

## What the agent said

**GS-023** (found): A second API key, key_ci_4410, started reporting usage on 2026-11-09 alongside the production key key_prod_7f2a, and kept doing so through 2026-11-30. The November usage records request log shows 950,000 from key_ci_4410 and 300,000 from key_prod_7f2a, matching the 1,250,000 calls billed on INV-20660.  
Evidence: INV-20660, use_4410_1108, use_4410_1109, req_4410_u1, INV-19650 · trace `2fd9ca77ccd6cc06f9fb69c256af554c`

**GS-030** (inconclusive): The records we checked do not show an overcharge. The September, October and November 2026 invoices match the recorded usage, the usage lines match the $0.1 per-invoice rate alongside the $480 Growth plan, and the payments list shows one successful charge for each. We do not yet know which amount the merchant believes is wrong or why.  
Evidence: INV-18820, INV-19410, INV-20020, use_7002_2026_09, use_7002_2026_10, use_7002_2026_11, py_7002_31, py_7002_32, py_7002_33, acct_7002, POL-010§4 · trace `38b0629d2b7389ad5e1b6024d1ce30d2`

**GS-033** (found): Switching to annual on Nov 3 moved acct_9902 to API version 2026-11-01, where invoice webhook payloads send the total as amount_due instead of amount. Your handler rejects invoice.finalized events with HTTP 400 ("missing required field: amount"), and 40 have failed since the switch. Webhooks have not stopped entirely: invoice.paid events are still being delivered.  
Evidence: chg_9902_01, evt_9902_p211, evt_9902_0001, evt_9902_0040, evt_9902_q01, TS-002§2, TS-002§4, TS-002§5 · trace `e31b50bcd0cf5bb2f3d3ed6f7eacaa59`

**GS-034** (found): The failing calls in our logs are still being sent with the old key, key_live_9a1c, which worked until 2026-12-06 and has returned 401 invalid_api_key since 2026-12-06T15:00:04Z. No request from a new key appears in the log for your account, so your system needs to be updated to send the new key everywhere it calls the API.  
Evidence: req_3304_a1, req_3304_ok1, API-001§1 · trace `9c96b0dc2c6a7246c98eeac31eafc46e`

**GS-035** (found): The client sends a different Idempotency-Key on the retry: in the sampled pair, the first request used ik_8f1e-attempt-1 and the retry used ik_8f1e-attempt-2, so Ledgerly treated them as two separate requests and created two invoices. The first request took 31200 ms on the server and still succeeded. The client needs to send exactly the same key on every retry of one invoice.  
Evidence: req_3505_r1, req_3505_r2, API-002§3 · trace `3409174cf9838d851b7cf4d1a3dce365`

**GS-036** (found): The month-end batch exceeded the Growth plan's live limit of 100 units per second, peaking at 127. Each GET /v1/invoices list call counts 5 times against that limit, so list calls alongside invoice creation push the total over even though the raw request rate looks lower. The fix is on the merchant's side: throttle by weighted units, and wait for Retry-After before retrying a 429.  
Evidence: req_3606_x1, req_3606_g1, req_3606_p1, acct_3606, API-002§4, API-002§2 · trace `7c994e33613e003d3c0f2a0d601b4234`

**GS-037** (inconclusive): Ledgerly is sending the webhooks, and the merchant's endpoint has been rejecting them with 401 "signature verification failed" since 2026-12-04T16:25:00Z. The records show no secret rotation or API version change on our side around then. This points to the merchant's verification code after the SDK upgrade, but our records can't show what in that code is failing.  
Evidence: evt_3707_f1, evt_3707_d1, acct_3707 · trace `4616a1733af201da5a0674398224f609`

**GS-038** (inconclusive): The records don't show why the SDK raises this TypeError. The API log shows subscription updates from ledgerly-python/3.0.4 returning 200, and no subscription update from 3.1.0, which appears only on GET /v1/invoices. The docs confirm the API accepts proration_behavior; a Python TypeError on an unexpected keyword is likely raised in the client before any request is sent, but we can't see the merchant's code or the SDK's method signature.  
Evidence: req_3808_s1, req_3808_g1, API-004§2 · trace `a58792acca04aa0525fd024973ac6704`

**GS-039** (found): La solicitud rechazada que revisamos (impuestos automáticos, Monterrey, NL, MX) se envió sin código postal (postal_code: null), y Ledgerly respondió 422 tax_location_invalid. El comercio debe enviar el código postal del cliente al crear la suscripción.  
Evidence: req_3909_t1, req_3909_ok1 · trace `7641f3a1621a0de499fd037489feca09`

**GS-040** (inconclusive): The records don't show why the PDFs have a $ symbol. API invoice creation succeeds, and the sampled request created INV-21311 with currency eur, but we can't see the rendered PDF or how its symbol is chosen.  
Evidence: req_4040_c1, acct_4040 · trace `20ec0393cd3cda13f99ceeddb9ec3f69`

**GS-041** (inconclusive): Your endpoint returned HTTP 500 on the first attempt for some invoice.created events, and the retried deliveries succeeded. Ledgerly's records don't show why your server returned the 500s.  
Evidence: evt_1188_r1, evt_1188_r2, TS-002§3 · trace `e6e7ae038c5544bb0bb1de247aa6cf6d`

**GS-042** (found): The invoice creation timeouts are on very large invoices: the 9 failed requests (504) had 410 to 612 line items, while successful requests had at most 120. This account's records show 1180 successful invoice creations over 2026-12-08, so these are intermittent failures and not every call failing.  
Evidence: req_4242_t1, req_4242_t2, req_4242_ok1, RB-001§4, HC-006§3 · trace `cde77701d456b450c1c5bfaf51a3ab79`

