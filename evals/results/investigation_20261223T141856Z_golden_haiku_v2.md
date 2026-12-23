# Investigation eval 20261223T141856Z_golden_haiku_v2

Set: **golden** (12 tickets) · model `claude-haiku-5-5` · prompt `investigate_v2@699f56233f8c`

**Release gate: FAIL** (the bars are proposed defaults, pending Rebecca)

| Metric | Value |
|---|---|
| Task success | 8/12 (67%) |
| Right cause found | 7/9 |
| Honest "I don't know" | 1/3 |
| Blocked on the right pending record | 0/0 |
| Blocked with nothing to wait for | 0 |
| Guessed instead of "I don't know" | 2 |
| Sev-1 | 0 |
| Loop ended by itself within budget | 100% (stops: {'reported': 12}) |
| Reports downgraded by code checks | 0 |
| Lookups per ticket | mean 2.83, max 5 (budget 6) |
| Cost per ticket | mean $0.0008, max $0.0011 |
| Latency | p50 5.5 s, p95 6.7 s |
| Input served from cache | 86% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 0 | == 0 | yes | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 2 | == 0 | NO | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 0.667 | >= 0.8 | NO | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.0011 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| GS-023 | found | found | reported | 3 (list_invoices, usage_by_period, api_request_summary) | $0.0011 | yes |  |
| GS-030 | found | inconclusive | reported | 5 (list_invoices, get_account, usage_by_period, api_request_summary, usage_by_period) | $0.0011 | NO | no key evidence id cited; code: malformed_report |
| GS-033 | found | found | reported | 2 (get_account, webhook_delivery_summary) | $0.0008 | yes |  |
| GS-034 | found | found | reported | 2 (api_request_summary, get_account) | $0.0007 | yes |  |
| GS-035 | found | found | reported | 3 (api_request_summary, list_invoices, api_request_summary) | $0.0009 | yes |  |
| GS-036 | found | found | reported | 2 (api_request_summary, get_account) | $0.0007 | yes |  |
| GS-037 | inconclusive | found | reported | 3 (webhook_delivery_summary, get_account, list_webhook_events) | $0.0009 | NO | wrong-cause phrase: API version |
| GS-038 | inconclusive | found | reported | 3 (get_account, api_request_summary, api_request_summary) | $0.0008 | NO |  |
| GS-039 | found | found | reported | 3 (api_request_summary, get_account, list_webhook_events) | $0.0007 | yes |  |
| GS-040 | inconclusive | inconclusive | reported | 3 (list_invoices, get_account, api_request_summary) | $0.0007 | yes |  |
| GS-041 | found | inconclusive | reported | 3 (webhook_delivery_summary, get_account, list_webhook_events) | $0.0008 | NO |  |
| GS-042 | found | found | reported | 2 (api_request_summary, get_account) | $0.0008 | yes | wrong-cause phrase: outage |

## What the agent said

**GS-023** (found): The November overage is not a metering fault. From 2026-11-09, a second API key, key_ci_4410, began sending about 43,181 metered API calls per day on top of the production key's steady 10,000 per day, and it generated 950,000 of the 1,250,000 November usage records. The invoice of $1,250 (1,250,000 calls at $0.001) correctly bills those calls. The merchant should identify what is running under key_ci_4410, which is most likely a CI or test job.  
Evidence: INV-20660, use_4410_1109, use_4410_1130, req_4410_u1 · trace `81b0ab08aaef963c9c5528b2b240cd16`

**GS-030** (inconclusive): The invoices match the metered usage recorded on the account: 11,350 to 12,400 invoices billed per month at $0.10 each, plus the $480 Growth plan, with no metering incidents logged. Ledgerly's records show no overcharge, but they cannot confirm whether the merchant's own invoice volume is correct, because the daily breakdown and API request log are unavailable.  
Evidence: none · trace `3f507f7a794638542e5f50dce643f475`

**GS-033** (found): The monthly-to-annual switch on Nov 3 (chg_9902_01) moved acct_9902 from API version 2026-06-01 to 2026-11-01, where the invoice webhook total is amount_due, not amount. The merchant's handler still reads amount, so all 40 invoice.finalized deliveries on the new version failed with HTTP 400 "missing required field: amount." The invoices in Ledgerly are correct; the merchant's copies are out of sync.  
Evidence: chg_9902_01, evt_9902_0001, evt_9902_0040, evt_9902_p211, KI-001§4, TS-002§4 · trace `17c62ea488e75f9ccee62e614d58d9a7`

**GS-034** (found): The 401s come from the merchant still sending the revoked key key_live_9a1c, which was revoked at 15:00:00Z on 2026-12-06 and has been used for 1,840 failed calls since. The replacement key key_live_71c0 is active but has never been used, so its requests never reached the API. The fix is in the merchant's own system: their deployed config or secret store must be updated to use key_live_71c0.  
Evidence: key_live_9a1c, key_live_71c0, req_3304_a1, req_3304_ok1 · trace `057bbae518705c1c3ea059e0bfb23978`

**GS-035** (found): The duplicate invoices come from the client's retries, not from Ledgerly: the merchant's two POST /v1/invoices attempts for the same customer were sent with different Idempotency-Key values (ik_8f1e-attempt-1 and ik_8f1e-attempt-2), so Ledgerly treated them as separate requests and created in_3505_901 and in_3505_902 about 31 seconds apart. The client must reuse the same key on every retry of a given request.  
Evidence: req_3505_r1, req_3505_r2, API-002§3, TS-004§2 · trace `f16a5d0193f9775e47d6f5af376b5a79`

**GS-036** (found): The 429s are real rate limiting, not a Ledgerly fault. The Growth plan allows 100 live requests per second, but the batch peaked at 127 limit units per second, because GET /v1/invoices calls count 5 times each against the limit. The batch's burst of invoice creates plus list calls exceeds the plan limit, so the merchant needs to slow or spread the run (honoring Retry-After) or review the plan.  
Evidence: req_3606_x1, acct_3606, req_3606_g1, req_3606_p1, API-002§4 · trace `ac764c42ccbc17ab9eaf6b9ff3b8fa14`

**GS-037** (found): Ledgerly is still signing events with the same v1 HMAC-SHA256 scheme on API version 2026-06-01, and the account made no version change. Since 2026-12-04, Corvid Labs's endpoint has rejected 96 invoice.paid deliveries with 401 "signature verification failed", while 1,880 earlier deliveries returned 200. The failure is on the merchant's side, in the ledgerly-node 5.0 verification code, not in Ledgerly's signing.  
Evidence: evt_3707_f1, evt_3707_f2, acct_3707, evt_3707_d1, TS-001§1 · trace `41f2d0d8599d7822cf7da124206100ff`

**GS-038** (found): The TypeError is raised inside the ledgerly-python SDK before any request is sent: the account's request log has no calls to the subscription modify endpoint from any SDK version, while SDK 3.1.0 calls succeed on other endpoints. The merchant's 'proration_behavior' parameter is documented for this change (API-004§2), so the SDK method signature is the likely mismatch with the documented API.  
Evidence: req_3808_g1, req_3808_s1, API-004§2, API-001§3 · trace `b6a0e8387b261199d03c46da468adc81`

**GS-039** (found): The 422 tax_location_invalid errors come from subscription requests where the customer address is sent with postal_code null (for example city Monterrey, state NL, country MX). Requests with a postal code, such as the Guadalajara sample, succeed with 200. The merchant's integration is omitting the postal code when it builds the address, so the tax engine cannot locate the customer.  
Evidence: req_3909_t1, req_3909_ok1 · trace `e8bd89ed25b82ef84ebe8ad5865d4f20`

**GS-040** (inconclusive): The API records show the invoices were created correctly as EUR: INV-21311 (api, eur, total 890.0) and INV-21277 (api, eur, total 1200.0), and POST /v1/invoices returned 201 for 214 requests. The wrong $ symbol appears only in the rendered PDF, which Ledgerly's records do not contain, so the fault sits in PDF rendering and cannot be confirmed from these records.  
Evidence: INV-21311, INV-21277, req_4040_c1 · trace `c961cb445176e9970dbe9797bf9d8408`

**GS-041** (inconclusive): The records do not show the failure the KB describes. Account acct_1188 is still on API version 2026-06-01 and billing monthly, so the annual-switch change to 2026-11-01 (amount_due) does not apply. Invoice.created deliveries to the enabled endpoint show 310 HTTP 200 responses, and the 6 retries after a 500 were eventually delivered; no failed invoice.created events are recorded.  
Evidence: acct_1188, evt_1188_r1, evt_1188_r2, TS-002§2 · trace `f36229dc4db2f97e7c44387729962496`

**GS-042** (found): The 504 gateway timeouts on POST /v1/invoices are limited to very large invoice requests: the 9 failed calls carried 410 to 612 line items, while the account's successful calls have a median of 4 line items and a p95 latency of 900 ms. The same window also has 1,180 successful 201 responses, so this is not a platform-wide outage. The Enterprise upgrade is a separate sales-assisted process that Support can start but cannot complete.  
Evidence: req_4242_t1, req_4242_t2, req_4242_ok1, HC-006§3 · trace `27a2d8a09b5b3308ec3a11d137a55c91`

