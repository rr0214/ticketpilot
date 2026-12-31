# Investigation eval 20261231T163409Z_golden_sonnet_rep2

Set: **golden** (12 tickets) · model `claude-sonnet-5-6` · prompt `investigate_v1@5ae740d79fe6`

**Release gate: FAIL** (the bars are proposed defaults, pending Rebecca)

| Metric | Value |
|---|---|
| Task success | 9/12 (75%) |
| Right cause found | 6/9 |
| Honest "I don't know" | 3/3 |
| Guessed instead of "I don't know" | 0 |
| Sev-1 | 0 |
| Loop ended by itself within budget | 100% (stops: {'reported': 12}) |
| Reports downgraded by code checks | 0 |
| Lookups per ticket | mean 2.25, max 5 (budget 6) |
| Cost per ticket | mean $0.0163, max $0.0267 |
| Latency | p50 6.8 s, p95 9.3 s |
| Input served from cache | 75% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 0 | == 0 | yes | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 0 | == 0 | yes | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 0.75 | >= 0.8 | NO | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.02665 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| GS-023 | found | found | reported | 4 (usage_by_period, list_invoices, usage_by_period, api_request_summary) | $0.0259 | yes |  |
| GS-030 | found | inconclusive | reported | 5 (list_invoices, get_account, list_payments, usage_by_period, api_request_summary) | $0.0266 | NO |  |
| GS-033 | found | found | reported | 3 (get_account, webhook_delivery_summary, list_webhook_events) | $0.0234 | yes |  |
| GS-034 | found | found | reported | 1 (api_request_summary) | $0.0172 | NO | cause missing key facts |
| GS-035 | found | found | reported | 1 (api_request_summary) | $0.0117 | yes |  |
| GS-036 | found | found | reported | 2 (api_request_summary, get_account) | $0.0140 | yes |  |
| GS-037 | inconclusive | inconclusive | reported | 2 (webhook_delivery_summary, get_account) | $0.0154 | yes | wrong-cause phrase: API version |
| GS-038 | inconclusive | inconclusive | reported | 2 (api_request_summary, get_account) | $0.0108 | yes |  |
| GS-039 | found | found | reported | 1 (api_request_summary) | $0.0089 | yes |  |
| GS-040 | inconclusive | inconclusive | reported | 2 (api_request_summary, get_account) | $0.0115 | yes | wrong-cause phrase: currency (is|was) (set to |)usd |
| GS-041 | found | inconclusive | reported | 2 (webhook_delivery_summary, list_webhook_events) | $0.0141 | NO |  |
| GS-042 | found | found | reported | 2 (api_request_summary, get_account) | $0.0158 | yes |  |

## What the agent said

**GS-023** (found): The November invoice is high because a second API key, key_ci_4410, sent usage records from 2026-11-09 through 2026-11-30, accounting for 950,000 of the 1,250,000 billed calls. The usual production key, key_prod_7f2a, accounts for 300,000. Ledgerly billed the usage_records requests it received, and no metering incident is on record.  
Evidence: INV-20660, INV-19650, use_4410_1108, use_4410_1109, use_4410_1130, req_4410_u1 · trace `3a8e29d37af6ee744f8e005e3f463422`

**GS-030** (inconclusive): The records reviewed show no overcharge: the invoices for September to November match the Growth plan fee plus the recorded metered usage, and each has one successful charge for its total. The records don't show what the customer expected to pay, or whether all the metered invoices were ones they meant to create.  
Evidence: INV-20020, INV-19410, INV-18820, INV-18230, acct_7002, py_7002_33, py_7002_32, py_7002_31, use_7002_2026_09, use_7002_2026_10, use_7002_2026_11 · trace `9797bfd6dceb7b6f5b477b6a5c3b0593`

**GS-033** (found): Switching from monthly to annual on 2026-11-03 moved acct_9902 from API version 2026-06-01 to 2026-11-01, where invoice webhooks send `amount_due` instead of `amount`. Your endpoint rejects `invoice.finalized` events with HTTP 400 "missing required field: amount", and 40 have failed since the switch. Webhooks have not stopped entirely: `invoice.paid` events are still delivered.  
Evidence: chg_9902_01, evt_9902_p211, evt_9902_0001, evt_9902_0040, evt_9902_q01, KI-001§4, TS-002§4, TS-002§5 · trace `3fa5fa7b734444f362efbb146ec80566`

**GS-034** (found): Your calls that get 401 invalid_api_key are still sending the old key, key_live_9a1c, which worked until the rejections began on 2026-12-06. The request log for your account shows no calls under any other key, so update the key wherever your system reads it and restart or redeploy those services.  
Evidence: req_3304_ok1, req_3304_a1, req_3304_a2 · trace `6295286c185e88a31b5f3f03f5605c14`

**GS-035** (found): Your client is not reusing the Idempotency-Key on retry: in the logged example the first request sent ik_8f1e-attempt-1 and the retry 31 seconds later sent ik_8f1e-attempt-2, so each created its own invoice (in_3505_901 and in_3505_902). The first request took 31200 ms on our server and still succeeded. Generate one key per invoice and send that exact value on every retry.  
Evidence: req_3505_r1, req_3505_r2, API-002§3 · trace `219337439acddba3d779b72c14fb7ee0`

**GS-036** (found): The month-end batch went over the Growth plan's live limit of 100 units per second, peaking at 127 units per second. GET /v1/invoices list calls count 5 times against that limit, so running them alongside the POST /v1/invoices calls pushes the total over even though the raw request rate looks lower.  
Evidence: req_3606_x1, req_3606_g1, req_3606_p1, acct_3606, API-002§4 · trace `ac268dd11ac510f9f7ab380e13309f1d`

**GS-037** (inconclusive): Ledgerly is sending the webhooks, and the merchant's endpoint is rejecting them with 401 "signature verification failed" from 2026-12-04T16:25:00Z. The records show no signing secret rotation since 2026-02-14 and the failed deliveries use the same API version, 2026-06-01, as the successful ones. This points to the merchant's side after the SDK upgrade, but Ledgerly's records cannot show what in their code is failing.  
Evidence: evt_3707_f1, evt_3707_d1, acct_3707 · trace `371e3b69d7513adb625064d3dcbcf691`

**GS-038** (inconclusive): The records do not show the cause of the TypeError. The API documents proration_behavior, but the request log shows no subscription update from ledgerly-python/3.1.0; the logged updates (POST /v1/subscriptions/{id}, status 200) came from ledgerly-python/3.0.4.  
Evidence: req_3808_s1, req_3808_g1, API-004§2 · trace `05d186c598faade553441a9bba54c44e`

**GS-039** (found): La solicitud rechazada de ejemplo, con impuestos automáticos, envió la dirección de Monterrey (NL, MX) sin código postal (postal_code null) y recibió 422 tax_location_invalid. El comercio debe enviar el código postal del cliente al crear la suscripción.  
Evidence: req_3909_t1, req_3909_ok1 · trace `745c6fc33632849912f859fb290ab288`

**GS-040** (inconclusive): The cause of the $ symbol is not established. The API log shows invoice creation succeeding, including a sample request for invoice INV-21311 with currency eur, but the records available here do not show how its PDF was rendered.  
Evidence: req_4040_c1, acct_4040 · trace `0526961c71e905aa9f1fbfe897fa9fc8`

**GS-041** (inconclusive): Your endpoint returned HTTP 500 on some first attempts to deliver invoice.created, and the retries succeeded. Ledgerly's records don't show why your server returned those errors. The annual-switch payload issue (TS-002) doesn't match, because these deliveries use API version 2026-06-01 and show as delivered.  
Evidence: evt_1188_r1, evt_1188_r2, TS-002§3 · trace `1140b4aa6db04c65563feaf153ff9d82`

**GS-042** (found): The 504 timeouts on invoice creation are hitting very large invoices: the 9 failed requests had 410 to 612 line items, while successful ones had at most 120. In this account's log, the other invoice requests succeeded (1180 with status 201) and customer lookups returned 200.  
Evidence: req_4242_t1, req_4242_t2, req_4242_ok1, acct_4242, RB-001§4, HC-006§3 · trace `dfada727292d4b22d98577893b37dd4a`

