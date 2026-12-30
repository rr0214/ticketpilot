# Investigation eval 20261223T142205Z_golden_haiku_v4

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
| Lookups per ticket | mean 2.75, max 4 (budget 6) |
| Cost per ticket | mean $0.0008, max $0.0011 |
| Latency | p50 5.8 s, p95 7.1 s |
| Input served from cache | 85% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 0 | == 0 | yes | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 1 | == 0 | NO | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 0.75 | >= 0.8 | NO | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.0011 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| GS-023 | found | found | reported | 3 (list_invoices, usage_by_period, api_request_summary) | $0.0011 | yes |  |
| GS-030 | found | inconclusive | reported | 4 (list_invoices, list_payments, usage_by_period, api_request_summary) | $0.0011 | NO |  |
| GS-033 | found | found | reported | 2 (get_account, webhook_delivery_summary) | $0.0008 | yes |  |
| GS-034 | found | found | reported | 3 (api_request_summary, get_account, api_request_summary) | $0.0008 | yes |  |
| GS-035 | found | found | reported | 2 (api_request_summary, get_account) | $0.0008 | yes | code: evidence_unknown:POST /v1/invoices |
| GS-036 | found | found | reported | 2 (api_request_summary, get_account) | $0.0007 | yes |  |
| GS-037 | inconclusive | found | reported | 3 (get_account, webhook_delivery_summary, list_webhook_events) | $0.0010 | NO | wrong-cause phrase: API version |
| GS-038 | inconclusive | inconclusive | reported | 3 (get_account, api_request_summary, api_request_summary) | $0.0008 | yes |  |
| GS-039 | found | found | reported | 2 (api_request_summary, get_account) | $0.0006 | yes |  |
| GS-040 | inconclusive | inconclusive | reported | 4 (get_account, list_invoices, api_request_summary, webhook_delivery_summary) | $0.0009 | yes |  |
| GS-041 | found | inconclusive | reported | 3 (webhook_delivery_summary, get_account, list_webhook_events) | $0.0008 | NO |  |
| GS-042 | found | found | reported | 2 (api_request_summary, get_account) | $0.0008 | yes | wrong-cause phrase: outage |

## What the agent said

**GS-023** (found): The November usage spike comes from a second API key, key_ci_4410, which started reporting about 43,181 metered API calls per day from November 9 onward, on top of the production key's steady 10,000 per day. That key accounts for 950,000 of the 1,250,000 November usage records, so the invoice is 1,250,000 calls at $0.001 = $1,250, versus 310,000 in October. The metering itself is recording what the API received, so the extra calls came from the key_ci_4410 workload, which looks like a CI or test job that is sending usage to production.  
Evidence: INV-20660, INV-19650, use_4410_1109, use_4410_1101, use_4410_1130, req_4410_u1 · trace `027a1e98ce40c42f4f709c9cbc97840d`

**GS-030** (inconclusive): The invoices match the recorded metered usage exactly. Each month's metered charge ($1,135 to $1,240, at $0.10 per invoice billed) equals the invoices_billed units on the meter, and no metering incident is recorded. The records do not show an overcharge: the customer's claim of about $3,600 over three months is not explained by the data available here.  
Evidence: INV-18230, INV-18820, INV-19410, INV-20020, use_7002_2026_08, use_7002_2026_11, py_7002_31 · trace `decfa93c65dda6342ce8ded04d04517a`

**GS-033** (found): Switching acct_9902 from monthly to annual on Nov 3 moved the account's API version from 2026-06-01 to 2026-11-01. On that version the invoice webhook payload uses amount_due instead of amount, so the merchant's handler rejects the 40 invoice.finalized events with HTTP 400 ("missing required field: amount"). The fix belongs to the merchant's webhook handler, which should read amount_due (falling back to amount), followed by replaying the failed events within the 30-day window.  
Evidence: chg_9902_01, evt_9902_0001, evt_9902_0040, evt_9902_p211, TS-002§2, KI-001§4 · trace `ac7282fdad6894fd21065636f2b9323d`

**GS-034** (found): The 401 errors come from the old key, key_live_9a1c, which was revoked at 2026-12-06 15:00:00. The new key key_live_71c0 was created at 14:59:00 but has never been used (last_used_at is null), so the merchant's integration is still sending the revoked key. The fix is for the merchant to deploy the new key in their own systems.  
Evidence: key_live_9a1c, key_live_71c0, req_3304_a1, req_3304_a2, req_3304_ok1 · trace `35284a4a1221aa07ab841fe2b962914e`

**GS-035** (found): The duplicate invoices came from the merchant's retry, not from Ledgerly. The two POST /v1/invoices requests for the same customer were sent with different Idempotency-Key values (ik_8f1e-attempt-1 and ik_8f1e-attempt-2), so Ledgerly treated them as separate requests and created in_3505_901 and in_3505_902. Idempotency only protects retries that reuse the same key.  
Evidence: req_3505_r1, req_3505_r2 · trace `02e5080ffdcff20c9db765a73da63b5f`

**GS-036** (found): The month-end batch on the Growth plan (100 requests/second live limit) peaked at 127 limit units per second, because the 540 GET /v1/invoices list calls each count 5 times against the limit. The rate limit was exceeded starting at 23:00:41Z and produced 27,990 rate_limited 429 responses; the batch is within the documented per-call rate only if list calls are weighted, so the batch needs to be paced or run with fewer list calls.  
Evidence: req_3606_x1, req_3606_p1, req_3606_g1, acct_3606, API-002§4 · trace `2f3c2352816840cf7fa0faf05d7ea329`

**GS-037** (found): Ledgerly's side is unchanged: the account stayed on API version 2026-06-01, the signature scheme is still v1 HMAC-SHA256, and the signing secret was last rotated 2026-02-14, before the failures. Deliveries succeeded until 2026-12-04 16:10 and then began returning 401 "signature verification failed" from the merchant's endpoint, which matches the timing of the ledgerly-node 4.2 to 5.0 upgrade. The verification failure is on the merchant's handler, most likely in the upgraded SDK's signature check or its secret configuration.  
Evidence: evt_3707_f1, evt_3707_d1, acct_3707 · trace `83816d5b3f466e0ece34ff589eb12439`

**GS-038** (inconclusive): Ledgerly's API logs show all subscription modify calls (POST /v1/subscriptions/{id}) were sent by ledgerly-python 3.0.4, not 3.1.0, and none carried proration_behavior. The TypeError is raised inside the client before any request is sent, so it would not appear in Ledgerly's logs. The likely cause is that the merchant's running code uses an older installed SDK (3.0.4) despite reporting 3.1.  
Evidence: req_3808_s1, req_3808_g1, API-004§2 · trace `ecd6a64bda3a0492ccaac54aa388dd65`

**GS-039** (found): Las solicitudes de creación de suscripción que fallan con 422 tax_location_invalid envían customer_address sin código postal (postal_code null), con automatic_tax activado. Las solicitudes exitosas para otras ciudades incluyen postal_code, así que el impuesto automático requiere el código postal para resolver la ubicación. El merchant debe enviar el postal_code del cliente en customer_address.  
Evidence: req_3909_t1, req_3909_ok1, acct_3909 · trace `5f12b5a159f7badc05c3fd472dfca565`

**GS-040** (inconclusive): The API-created EUR invoices were stored with the correct currency: POST /v1/invoices requests returned 201 with currency eur (sample req_4040_c1 for INV-21311), and INV-21311, INV-21277 are listed as eur. The records do not show where the PDF symbol is set, so the cause of the $ rendering is not established.  
Evidence: INV-21311, INV-21277, INV-21290, req_4040_c1, acct_4040 · trace `ecb56643af720c607ae2091b8263474d`

**GS-041** (inconclusive): The records do not match the known annual-plan API version issue. Account acct_1188 is still on monthly billing and API version 2026-06-01, and all 310 invoice.created deliveries since 2026-11-07 show HTTP 200 with status delivered. The only failures are 6 retries after HTTP 500, and the final retry succeeded, so the cause of the intermittent 500s is not visible in Ledgerly's records.  
Evidence: acct_1188, evt_1188_r1, evt_1188_r2, TS-002§1 · trace `59a4f159de92b848d051f13ef54b7b1f`

**GS-042** (found): Parcelpoint's invoice-creation 504s are all on very large invoices: the 9 gateway_timeout calls carried 410 to 612 line items, while every successful call carried at most 120 (median 4). The timeouts are therefore tied to invoice size, not to a platform-wide outage. Enterprise upgrade is a sales-assisted process and cannot be switched by Support.  
Evidence: req_4242_t1, req_4242_t2, req_4242_ok1, acct_4242, HC-006§3 · trace `3ebf78195cea279b51b71b1c310b7c34`

