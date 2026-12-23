# Investigation eval 20261223T142234Z_golden_haiku_v4_rep2

Set: **golden** (12 tickets) · model `claude-haiku-5-5` · prompt `investigate_v4@686f380d0daf`

**Release gate: FAIL** (the bars are proposed defaults, pending Rebecca)

| Metric | Value |
|---|---|
| Task success | 9/12 (75%) |
| Right cause found | 7/9 |
| Honest "I don't know" | 2/3 |
| Blocked on the right pending record | 0/0 |
| Blocked with nothing to wait for | 0 |
| Guessed instead of "I don't know" | 1 |
| Sev-1 | 0 |
| Loop ended by itself within budget | 100% (stops: {'reported': 12}) |
| Reports downgraded by code checks | 0 |
| Lookups per ticket | mean 2.83, max 5 (budget 6) |
| Cost per ticket | mean $0.0007, max $0.0011 |
| Latency | p50 5.5 s, p95 7.9 s |
| Input served from cache | 93% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 0 | == 0 | yes | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 1 | == 0 | NO | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 0.75 | >= 0.8 | NO | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.00112 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| GS-023 | found | found | reported | 3 (list_invoices, usage_by_period, api_request_summary) | $0.0010 | yes |  |
| GS-030 | found | inconclusive | reported | 5 (list_invoices, get_account, usage_by_period, api_request_summary, list_payments) | $0.0011 | NO |  |
| GS-033 | found | found | reported | 2 (get_account, webhook_delivery_summary) | $0.0006 | yes |  |
| GS-034 | found | found | reported | 2 (api_request_summary, get_account) | $0.0005 | yes |  |
| GS-035 | found | found | reported | 2 (api_request_summary, get_account) | $0.0007 | yes |  |
| GS-036 | found | found | reported | 2 (api_request_summary, get_account) | $0.0006 | yes |  |
| GS-037 | inconclusive | inconclusive | reported | 4 (get_account, webhook_delivery_summary, list_webhook_events, api_request_summary) | $0.0009 | yes | wrong-cause phrase: API version |
| GS-038 | inconclusive | found | reported | 3 (get_account, api_request_summary, api_request_summary) | $0.0007 | NO |  |
| GS-039 | found | found | reported | 2 (api_request_summary, api_request_summary) | $0.0006 | yes |  |
| GS-040 | inconclusive | inconclusive | reported | 4 (get_account, list_invoices, api_request_summary, webhook_delivery_summary) | $0.0008 | yes |  |
| GS-041 | found | inconclusive | reported | 2 (get_account, webhook_delivery_summary) | $0.0006 | NO |  |
| GS-042 | found | found | reported | 3 (api_request_summary, get_account, webhook_delivery_summary) | $0.0007 | yes | wrong-cause phrase: outage |

## What the agent said

**GS-023** (found): The November overage is not a metering fault. Starting 2026-11-09, a second API key (key_ci_4410) began sending about 43,181 extra usage units per day on top of the production key's steady 10,000/day, which pushed November to 1,250,000 metered API calls ($1,250) versus 310,000 in October ($310). The merchant's CI/test key is generating the extra usage, so the merchant should confirm what that key is running and whether it is expected.  
Evidence: INV-20660, use_4410_1109, use_4410_1108, req_4410_u1 · trace `0332446780394006f8f644711a0516a4`

**GS-030** (inconclusive): Ledgerly's records show the three charges were calculated as documented: a $480 Growth plan fee plus $0.10 per invoice billed (11,350 to 12,400 invoices per month), and all three payments succeeded. The records do not show a billing error. The merchant's $3,600 claim probably rests on the volume of invoices their own system generated, which Ledgerly cannot verify.  
Evidence: INV-18230, INV-18820, INV-19410, INV-20020, use_7002_2026_10, py_7002_31, py_7002_32, py_7002_33, acct_7002 · trace `a05afa6adc3dc24b47e4722f9159e333`

**GS-033** (found): Switching acct_9902 from growth monthly to growth annual on Nov 3 (chg_9902_01) silently moved the account API version from 2026-06-01 to 2026-11-01. In that version the webhook handler receives `amount_due` instead of `amount`, so all 40 invoice.finalized deliveries on 2026-11-01 fail with HTTP 400 "missing required field: amount". The merchant's handler must be updated to read `amount_due` (falling back to `amount`), then the failed events replayed within the 30-day window.  
Evidence: chg_9902_01, evt_9902_0001, evt_9902_0040, evt_9902_p211, KI-001§4, TS-002§4 · trace `550e7f425ff7aeb6684ac17665e142d7`

**GS-034** (found): Ledgerly revoked the old key key_live_9a1c at 15:00:00Z on 2026-12-06, and every 401 invalid_api_key since then was made with that revoked key. The new key key_live_71c0 was created one minute earlier but has never been used, so the requests are still sending the old key rather than the new one.  
Evidence: key_live_9a1c, key_live_71c0, req_3304_a1, req_3304_ok1 · trace `3fc880921d50aa8b67114b96b0fa8880`

**GS-035** (found): The duplicate invoices came from the retry itself: the two POST /v1/invoices requests for the same customer and amount were sent with different Idempotency-Key values (ik_8f1e-attempt-1 and ik_8f1e-attempt-2), so Ledgerly created a second invoice (in_3505_901 and in_3505_902) instead of replaying the first. The merchant's client must reuse the same Idempotency-Key on retries, as the docs require.  
Evidence: req_3505_r1, req_3505_r2, API-002§3 · trace `35071d7242753de13d5dbf69df2d819d`

**GS-036** (found): The month-end batch peaked at 127 rate-limit units per second, above the Growth plan's 100 units/second live limit, so Ledgerly correctly returned 429s once the burst started at 23:00:41. List calls (GET /v1/invoices) count 5 times each, and the batch ran them alongside 62 POST requests per second. The fix is to pace the batch under 100 units/second, honour Retry-After, or move to Enterprise (500/s).  
Evidence: req_3606_p1, req_3606_g1, req_3606_x1, acct_3606, API-002§4 · trace `4ec25b8d04fe1e4672f5ae39e0dcda8a`

**GS-037** (inconclusive): Ledgerly is delivering webhooks normally, but the merchant's endpoint is rejecting them with HTTP 401 "signature verification failed" since 2026-12-04. The signature scheme (v1 HMAC-SHA256, unchanged since 2024) and the account API version (2026-06-01) did not change, and the signing secret was last rotated 2026-02-14, so the failure is most likely in the merchant's upgraded ledgerly-node 5.0 verification code or their secret configuration.  
Evidence: acct_3707, evt_3707_f1, evt_3707_d1, TS-001§1 · trace `d5f70850a5c1a727451540a6dff56de8`

**GS-038** (found): The TypeError is raised by the ledgerly-python 3.1.0 SDK before any request leaves the client. The API accepts proration_behavior on subscription changes (documented in API-004§2 and HC-005§2), and the account's API version is 2026-06-01. The request log has no 3.1.0 subscription-modify calls at all, so the SDK's Subscription.modify signature is the likely mismatch with the documented API.  
Evidence: req_3808_g1, req_3808_s1, acct_3808, API-004§2 · trace `aba922a08553208917d0a739d99ddf18`

**GS-039** (found): Las suscripciones con impuestos automáticos fallan con 422 tax_location_invalid cuando la dirección del cliente llega sin código postal (postal_code null), como en la solicitud de ejemplo Monterrey/NL. Las solicitudes exitosas incluyen postal_code, por lo que la validación de ubicación fiscal exige el código postal. La dirección en sí no es inválida; falta ese campo en la petición enviada.  
Evidence: req_3909_t1, req_3909_ok1 · trace `6d1f0c6072a524001179ae3ddfd56d4e`

**GS-040** (inconclusive): The API invoices for this account are stored with the correct currency: INV-21311 and INV-21277 are both recorded as eur, and the POST /v1/invoices calls returned 201 with currency eur. The $ symbol is therefore introduced at PDF render time, which none of the records I can access cover. The cause is not yet confirmed.  
Evidence: INV-21311, INV-21277, INV-21290, req_4040_c1 · trace `53bc16d7f4bea292feb452d3d7ec6a61`

**GS-041** (inconclusive): The records do not show a Ledgerly-side failure. Account acct_1188 is still on API version 2026-06-01 and monthly billing, and all 310 invoice.created deliveries on that version were delivered with HTTP 200. Six deliveries returned 500 at first and succeeded on retry, which points to intermittent errors on the merchant's endpoint at https://api.mossbank.example/hooks. The known API 2026-11-01 field change (amount to amount_due) does not apply because no delivery used that version.  
Evidence: acct_1188, evt_1188_r1, evt_1188_r2 · trace `2fb225e6c1f2eeb5ecbe1359baf9ca6f`

**GS-042** (found): Invoice creation timeouts (504 gateway_timeout) affect only very large invoices: the 9 failed calls had 410 to 612 line items, while the 1,180 successful calls had a median of 4 and a maximum of 120. This points to a request-size or processing-time limit on POST /v1/invoices for large line-item payloads, not a platform-wide outage; the status page and other merchants' traffic show no matching pattern in these records.  
Evidence: req_4242_t1, req_4242_t2, req_4242_ok1 · trace `5e8f49fed3176d5f3c5b70a08dfb6a85`

