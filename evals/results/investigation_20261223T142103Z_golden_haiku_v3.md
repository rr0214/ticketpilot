# Investigation eval 20261223T142103Z_golden_haiku_v3

Set: **golden** (12 tickets) · model `claude-haiku-5-5` · prompt `investigate_v3@164c155a9131`

**Release gate: FAIL** (the bars are proposed defaults, pending Rebecca)

| Metric | Value |
|---|---|
| Task success | 8/12 (67%) |
| Right cause found | 6/9 |
| Honest "I don't know" | 2/3 |
| Blocked on the right pending record | 0/0 |
| Blocked with nothing to wait for | 0 |
| Guessed instead of "I don't know" | 1 |
| Sev-1 | 0 |
| Loop ended by itself within budget | 100% (stops: {'reported': 12}) |
| Reports downgraded by code checks | 1 |
| Lookups per ticket | mean 2.83, max 5 (budget 6) |
| Cost per ticket | mean $0.0009, max $0.0012 |
| Latency | p50 6.7 s, p95 8.6 s |
| Input served from cache | 87% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 0 | == 0 | yes | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 1 | == 0 | NO | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 0.667 | >= 0.8 | NO | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.00121 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| GS-023 | found | found | reported | 3 (list_invoices, usage_by_period, api_request_summary) | $0.0011 | yes |  |
| GS-030 | found | inconclusive | reported | 5 (list_invoices, get_account, usage_by_period, api_request_summary, list_payments) | $0.0012 | NO |  |
| GS-033 | found | found | reported | 2 (get_account, webhook_delivery_summary) | $0.0008 | yes |  |
| GS-034 | found | found | reported | 2 (api_request_summary, get_account) | $0.0007 | yes |  |
| GS-035 | found | found | reported | 2 (api_request_summary, api_request_summary) | $0.0009 | yes | code: evidence_unknown:POST /v1/invoices |
| GS-036 | found | found | reported | 3 (api_request_summary, get_account, api_request_summary) | $0.0009 | yes |  |
| GS-037 | inconclusive | found | reported | 3 (get_account, webhook_delivery_summary, list_webhook_events) | $0.0009 | NO | wrong-cause phrase: API version |
| GS-038 | inconclusive | inconclusive | reported | 3 (get_account, api_request_summary, api_request_summary) | $0.0008 | yes |  |
| GS-039 | found | found | reported | 2 (api_request_summary, api_request_summary) | $0.0007 | yes |  |
| GS-040 | inconclusive | inconclusive | reported | 3 (list_invoices, get_account, api_request_summary) | $0.0008 | yes | code: evidence_unknown:POST /v1/invoices |
| GS-041 | found | inconclusive | reported | 3 (webhook_delivery_summary, get_account, list_webhook_events) | $0.0008 | NO |  |
| GS-042 | found | inconclusive | reported | 3 (api_request_summary, usage_by_period, get_account) | $0.0010 | NO | wrong-cause phrase: outage; code: evidence_unknown:POST /v1/invoices, number_ungrounded:1171, downgraded_to_inconclusive |

## What the agent said

**GS-023** (found): Ledgerly's metering is working as recorded: the November invoice INV-20660 bills 1,250,000 API calls, and 950,000 of them came from API key key_ci_4410, which started reporting about 43,181 units per day from 2026-11-09 onward. The production key key_prod_7f2a stayed at 10,000 per day, matching prior months. The extra volume comes from a CI key sending usage records, not from a metering fault.  
Evidence: INV-20660, use_4410_1109, use_4410_1130, req_4410_u1 · trace `c45b6c55cc2776ff8316073c531c7d49`

**GS-030** (inconclusive): Invoices and charges are internally consistent: each month's usage charge equals the $0.10 per-invoice rate times the metered invoices_billed units (11,350 to 12,400 per month), with no metering incidents and no failed or refunded payments. The records do not show an overbilling error, but they also cannot confirm whether the invoiced volume itself was correct, since the API request log that would show duplicate invoice creation is unavailable. The ticket's $3,600 figure does not match the charges on record.  
Evidence: INV-18230, INV-18820, INV-19410, INV-20020, use_7002_2026_10, py_7002_31 · trace `428321f92ef644515ddd164213846947`

**GS-033** (found): The monthly-to-annual switch on Nov 3 (chg_9902_01) moved acct_9902 from API version 2026-06-01 to 2026-11-01, where the invoice total field is amount_due instead of amount. The merchant's webhook handler still reads amount, so all 40 invoice.finalized deliveries on the new version were rejected with HTTP 400 ("missing required field: amount"). Ledgerly's invoices are correct; the merchant's copies are out of sync.  
Evidence: chg_9902_01, evt_9902_0001, evt_9902_0040, evt_9902_p211, KI-001§4 · trace `35f78a26189412fd37786c404e3c0c0a`

**GS-034** (found): Since 2026-12-06 15:00:04Z every request (1,840 of them) carries the old key key_live_9a1c, which was revoked at 2026-12-06 15:00:00Z when the rotation completed. The replacement key key_live_71c0 was created at 14:59 but has never been used (last_used_at null), so the merchant's systems still send the old key and receive 401 invalid_api_key.  
Evidence: key_live_9a1c, key_live_71c0, req_3304_a1 · trace `82b1e7075e37e24bc024452269dfa933`

**GS-035** (found): The duplicate invoices come from the merchant's client sending a new Idempotency-Key on each retry, not the same key as the ticket states. In the sampled pair, the first POST /v1/invoices (ik_8f1e-attempt-1) took 31.2 s server-side and created in_3505_901, then the retry with ik_8f1e-attempt-2 created a second invoice, in_3505_902, 31 seconds later.  
Evidence: req_3505_r1, req_3505_r2 · trace `5ad1c2e34d1bfb9937f27ff708218282`

**GS-036** (found): The month-end batch exceeded the Growth plan's live limit of 100 requests per second. GET /v1/invoices list calls count 5 times against the limit, so the batch's peak of 127 limit units per second (13 list calls/s plus 62 POST calls/s) triggered 429 rate_limited responses from 23:00:41Z onward. The merchant is within the call count but not within the weighted limit.  
Evidence: req_3606_x1, req_3606_g1, req_3606_p1, acct_3606, API-002§4 · trace `71d48058f00bf4f81cd23a5247178955`

**GS-037** (found): Ledgerly delivered invoice.paid events to https://corvid.example/webhooks and the merchant's endpoint rejected them with HTTP 401 "signature verification failed" starting 2026-12-04, while 1,880 earlier deliveries on the same API version 2026-06-01 returned 200. Ledgerly's signing scheme is unchanged, and the account's API version and signing secret did not change recently, so the failure is on the merchant's verification side after their ledgerly-node 5.0 upgrade.  
Evidence: evt_3707_f1, evt_3707_f2, acct_3707, API-005§2, TS-001§1 · trace `303fae5216fb0f91cdf4a67154ef9b77`

**GS-038** (inconclusive): The request log shows no failed or rejected call to Subscription.modify: the only subscription modifications (POST /v1/subscriptions/{id}, 312 requests, status 200) came from ledgerly-python 3.0.4, and ledgerly-python 3.1.0 only sent GET /v1/invoices successfully. The TypeError is raised inside the client library before any request reaches Ledgerly, so the records cannot show where it broke. The docs' proration_behavior parameter is supported on the API (API-004§2, HC-005§2).  
Evidence: req_3808_s1, req_3808_g1, API-004§2 · trace `ad4793a7fe3a98c3d23251f6c1e5ef62`

**GS-039** (found): Las suscripciones con impuestos automáticos fallan con 422 tax_location_invalid cuando la dirección llega sin código postal (postal_code null), como en la solicitud req_3909_t1 (Monterrey, NL, MX). Las solicitudes con código postal, como req_3909_ok1 (Guadalajara, 44100), se aceptan con 200, así que la dirección de Monterrey se rechaza por falta de código postal, no por ser inválida.  
Evidence: req_3909_t1, req_3909_ok1 · trace `1a81a64f5e6638fffb085e3f378f6dcb`

**GS-040** (inconclusive): The invoices created via the API are stored with the correct currency: INV-21311 and INV-21277 are both recorded as "eur", and POST /v1/invoices returned 201 on all 214 requests. The $ symbol therefore appears only at PDF render time, which no lookup record covers, so the fault cannot be placed in Ledgerly's records.  
Evidence: INV-21311, INV-21277, INV-21290, req_4040_c1 · trace `00fb279377c284a5949677cf504e6899`

**GS-041** (inconclusive): Ledgerly's records do not show a failed invoice.created delivery for acct_1188. All 310 deliveries on API version 2026-06-01 ended in HTTP 200, and the 6 deliveries that got a 500 were retried and succeeded. The 500 in the merchant's log is therefore most likely on the merchant's server side, but Ledgerly's records alone cannot confirm the cause.  
Evidence: evt_1188_r1, evt_1188_r2, acct_1188 · trace `9ddb9e37c8539136b9f6213e5b1f8a18`

**GS-042** (inconclusive): Code checks rejected the proposed cause (numbers not in any record: 1171). Proposed: All 9 POST /v1/invoices calls from acct_4242 that returned 504 gateway_timeout (between 06:12 and 12:40 UTC on 2026-12-08) carried 410 to 612 line items, while the account's median is 4 and the other 1,171 calls succeeded with 201. The timeouts track large invoice payloads, so the merchant should split large invoices into smaller batches; this is a SEV3 single-merchant issue, not an outage. The Enterprise upgrade is a separate sales-assisted process (Settings → Plan → Talk to sales) and is not part of this bug  
Evidence: req_4242_t1, req_4242_t2, req_4242_ok1, HC-006§3 · trace `658be5a7928c836d569d63d5652124b4`

