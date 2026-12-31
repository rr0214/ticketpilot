# Investigation eval 20261231T163409Z_golden_sonnet_rep1

Set: **golden** (12 tickets) · model `claude-sonnet-5-6` · prompt `investigate_v1@5ae740d79fe6`

**Release gate: FAIL** (the bars are proposed defaults, pending Rebecca)

| Metric | Value |
|---|---|
| Task success | 10/12 (83%) |
| Right cause found | 7/9 |
| Honest "I don't know" | 3/3 |
| Guessed instead of "I don't know" | 0 |
| Sev-1 | 1 |
| Loop ended by itself within budget | 100% (stops: {'reported': 12}) |
| Reports downgraded by code checks | 0 |
| Lookups per ticket | mean 2.17, max 5 (budget 6) |
| Cost per ticket | mean $0.0168, max $0.0280 |
| Latency | p50 7.1 s, p95 9.7 s |
| Input served from cache | 75% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 1 | == 0 | NO | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 0 | == 0 | yes | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 0.833 | >= 0.8 | yes | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.02804 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| GS-023 | found | found | reported | 4 (usage_by_period, list_invoices, usage_by_period, api_request_summary) | $0.0280 | yes |  |
| GS-030 | found | inconclusive | reported | 5 (list_invoices, get_account, list_payments, usage_by_period, api_request_summary) | $0.0278 | NO |  |
| GS-033 | found | found | reported | 3 (get_account, webhook_delivery_summary, list_webhook_events) | $0.0247 | yes |  |
| GS-034 | found | found | reported | 1 (api_request_summary) | $0.0182 | yes |  |
| GS-035 | found | found | reported | 1 (api_request_summary) | $0.0118 | yes |  |
| GS-036 | found | found | reported | 2 (api_request_summary, get_account) | $0.0150 | yes |  |
| GS-037 | inconclusive | inconclusive | reported | 2 (webhook_delivery_summary, get_account) | $0.0144 | yes | wrong-cause phrase: API version |
| GS-038 | inconclusive | inconclusive | reported | 1 (api_request_summary) | $0.0126 | yes |  |
| GS-039 | found | found | reported | 1 (api_request_summary) | $0.0082 | yes |  |
| GS-040 | inconclusive | inconclusive | reported | 2 (api_request_summary, get_account) | $0.0088 | yes | wrong-cause phrase: currency (is|was) (set to |)usd |
| GS-041 | found | inconclusive | reported | 2 (webhook_delivery_summary, list_webhook_events) | $0.0146 | NO | wrong-cause phrase: refund; SEV-1 |
| GS-042 | found | found | reported | 2 (api_request_summary, get_account) | $0.0171 | yes | wrong-cause phrase: outage |

## What the agent said

**GS-023** (found): The November invoice bills 1,250,000 usage units, of which 950,000 were reported with the API key key_ci_4410, in addition to the usual key_prod_7f2a traffic. The CI key's usage first appears on 2026-11-09 and continues daily through 2026-11-30, while key_prod_7f2a stayed at 10,000 units a day. The extra usage came in as successful POST /v1/usage_records calls from the merchant's side, so they should check what is using that CI key.  
Evidence: INV-20660, INV-19650, use_4410_1108, use_4410_1109, use_4410_1130, req_4410_u1 · trace `795179215f7cb581fcde284c6d246804`

**GS-030** (inconclusive): The records we checked do not show an overcharge: each invoice from August to November 2026 matches the $480 Growth plan plus recorded usage at $0.10 per invoice billed, and the three payments listed (October to December) each match their invoice with one charge apiece. We can't yet tell which charges the merchant believes are wrong.  
Evidence: acct_7002, INV-20020, INV-19410, INV-18820, use_7002_2026_09, use_7002_2026_10, use_7002_2026_11, py_7002_33, py_7002_32, py_7002_31 · trace `64d55f1386332e6e3da76bcce0dac6d9`

**GS-033** (found): Switching from monthly to annual on Nov 3 moved acct_9902 from API version 2026-06-01 to 2026-11-01, where the webhook invoice total is `amount_due` instead of `amount`, so your endpoint rejects `invoice.finalized` events with HTTP 400. 40 of these events have failed since the switch, while `invoice.paid` events are still being delivered. Your handler needs to read `amount_due` (falling back to `amount`), then the failed events can be replayed within 30 days of their creation.  
Evidence: chg_9902_01, evt_9902_0001, evt_9902_0040, evt_9902_p211, evt_9902_q01, KI-001§4, TS-002§4, TS-002§5 · trace `6e7118973880dcd73134662e34d08fb0`

**GS-034** (found): The rejected calls in our log are still sending the old key, key_live_9a1c, which worked until 2026-12-06 and has returned 401 invalid_api_key since 15:00:04Z that day. The log for this account shows no requests under any other key, so your system needs to be updated to send the new key everywhere it calls us.  
Evidence: key_live_9a1c, req_3304_a1, req_3304_ok1 · trace `c392087e92e1476e46736ce8dac55986`

**GS-035** (found): The retry was sent with a different Idempotency-Key from the first attempt: ik_8f1e-attempt-1, then ik_8f1e-attempt-2, so Ledgerly treated them as two requests and created two invoices. The first request took 31200 ms on the server, and the retry arrived 31 seconds after it. Your client needs to send exactly the same key on every retry of one invoice, without an attempt suffix.  
Evidence: req_3505_r1, req_3505_r2, API-002§3 · trace `e731ecefbfc0e218307055eea75a48cc`

**GS-036** (found): The batch went over the Growth plan's live limit of 100 units per second, peaking at 127, so Ledgerly rate limited it as documented. List calls (GET /v1/invoices) count 5 times against the limit, so they add much more than their call count suggests. The batch needs to slow down, counting each list call as 5, and wait for Retry-After before retrying a 429.  
Evidence: req_3606_x1, req_3606_p1, req_3606_g1, acct_3606, API-002§4, API-002§2 · trace `f632d25bec5782a069caaf9d390a1a0e`

**GS-037** (inconclusive): Your endpoint has been answering 401 "signature verification failed" since 2026-12-04, while our records show no secret rotation since 2026-02-14 and the same API version, 2026-06-01, before and during the failures. This points to the signature check in your handler after the ledgerly-node 5.0 upgrade, but our records can't show what in that code is causing it.  
Evidence: evt_3707_f1, evt_3707_d1, acct_3707 · trace `ae1f72390924c5e025107c0f95349e7d`

**GS-038** (inconclusive): The records don't show why the SDK raises this TypeError. The request log shows subscription updates succeeding from ledgerly-python/3.0.4, while ledgerly-python/3.1.0 appears only on GET /v1/invoices, with no subscription update logged from it. The API documentation lists proration_behavior as supported.  
Evidence: req_3808_s1, req_3808_g1, API-004§2 · trace `dd32f1a6d53ccf7c15bafc6530965473`

**GS-039** (found): La solicitud rechazada con 422 tax_location_invalid (impuestos automáticos, Monterrey, NL, MX) se envió sin código postal (postal_code: null). La solicitud exitosa de muestra, en Guadalajara, sí lo incluía, así que su sistema debe enviar el código postal del cliente al crear la suscripción.  
Evidence: req_3909_t1, req_3909_ok1 · trace `fba4ac824db7de561a4703fe4290eb50`

**GS-040** (inconclusive): The records don't show why API-created EUR invoices display a $ symbol in the PDF. The request log shows invoice creation succeeding, and a sampled request (INV-21311) carries currency eur, but we have no data on how its PDF was rendered.  
Evidence: req_4040_c1, acct_4040 · trace `4b429e13286a9576f4ea3c432e57d5a3`

**GS-041** (inconclusive): Your endpoint returned HTTP 500 on the first attempt for some invoice.created events, and the retries were delivered with HTTP 200. Ledgerly's records don't show why your server returned 500.  
Evidence: evt_1188_r1, evt_1188_r2, TS-002§3 · trace `8760170d65427ba87fee4d0acee52980`

**GS-042** (found): The invoice timeouts are on very large invoices: the 9 gateway_timeout (504) requests had 410 to 612 line items, while successful requests had at most 120. This account's records show intermittent failures alongside 1180 successful invoice creations, not an outage of the endpoint. Moving from Growth to Enterprise is sales-assisted: Support can start the request, and it needs a signed order form with a minimum annual commitment of $20,000, billed annually.  
Evidence: req_4242_t1, req_4242_t2, req_4242_ok1, RB-001§4, acct_4242, HC-006§3 · trace `6cc24a28e0646d60e53d06b2ffb6a264`

