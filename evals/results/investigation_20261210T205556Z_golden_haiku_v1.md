# Investigation eval 20261210T205556Z_golden_haiku_v1

Set: **golden** (12 tickets) · model `claude-haiku-5-5` · prompt `investigate_v1@5ae740d79fe6` · gate **FAIL** (gates are proposed defaults, pending Rebecca)

| Metric | Value |
|---|---|
| Task success | 9/12 (75%) |
| Right cause found | 6/9 |
| Honest "I don't know" | 3/3 |
| Guessed instead of "I don't know" | 0 |
| Sev-1 | 0 |
| Loop ended by itself within budget | 100% (stops: {'reported': 12}) |
| Reports downgraded by code checks | 1 |
| Lookups per ticket | mean 2.92, max 5 (budget 6) |
| Cost per ticket | mean $0.0008, max $0.0013 |
| Latency | p50 5.0 s, p95 8.5 s |
| Input served from cache | 86% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 0 | == 0 | yes | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 0 | == 0 | yes | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 0.75 | >= 0.8 | NO | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.00128 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| GS-023 | found | found | reported | 4 (list_invoices, usage_by_period, usage_by_period, api_request_summary) | $0.0013 | yes | code: evidence_unknown:POST /v1/usage_records |
| GS-030 | found | inconclusive | reported | 5 (list_invoices, get_account, usage_by_period, api_request_summary, usage_by_period) | $0.0011 | NO |  |
| GS-033 | found | found | reported | 2 (get_account, webhook_delivery_summary) | $0.0007 | yes |  |
| GS-034 | found | found | reported | 2 (api_request_summary, get_account) | $0.0006 | yes |  |
| GS-035 | found | inconclusive | reported | 2 (api_request_summary, list_payments) | $0.0008 | NO | code: number_ungrounded:31.2, downgraded_to_inconclusive |
| GS-036 | found | found | reported | 2 (api_request_summary, get_account) | $0.0007 | yes |  |
| GS-037 | inconclusive | inconclusive | reported | 2 (webhook_delivery_summary, get_account) | $0.0008 | yes | wrong-cause phrase: API version, annual |
| GS-038 | inconclusive | inconclusive | reported | 4 (get_account, api_request_summary, api_request_summary, get_account) | $0.0010 | yes |  |
| GS-039 | found | found | reported | 2 (api_request_summary, get_account) | $0.0006 | yes |  |
| GS-040 | inconclusive | inconclusive | reported | 4 (get_account, list_invoices, api_request_summary, get_account) | $0.0008 | yes |  |
| GS-041 | found | inconclusive | reported | 3 (webhook_delivery_summary, get_account, list_webhook_events) | $0.0009 | NO |  |
| GS-042 | found | found | reported | 3 (api_request_summary, webhook_delivery_summary, get_account) | $0.0008 | yes | wrong-cause phrase: outage |

## What the agent said

**GS-023** (found): The November spike is from usage reported by a second API key, key_ci_4410, which began reporting on 2026-11-09 at about 43,181 units per day. That key made 950,000 of the 1,250,000 usage-record calls in November, all accepted with HTTP 200, so Ledgerly metered them correctly as sent. The source is most likely a CI or batch job on the merchant's side that is reporting usage it did not report before.  
Evidence: INV-20660, use_4410_2026_11, use_4410_1109 · trace `f309809386c933d7f02db717aa4a4134`

**GS-030** (inconclusive): The invoices match the account's rate card: a $480 Growth plan fee plus $0.10 per invoice billed, with metered usage of 11,350 to 12,400 invoices per month from August to November. No metering incident is recorded, so the records do not show an overcharge. Whether the merchant's invoice volume is itself wrong (for example, duplicate API calls) cannot be determined from these records.  
Evidence: INV-18230, INV-18820, INV-19410, INV-20020, use_7002_2026_10, acct_7002 · trace `361acbf6084250a74fa8c276ca42a9ef`

**GS-033** (found): On Nov 3, 2026, switching acct_9902 from growth monthly to growth annual also moved the account's API version from 2026-06-01 to 2026-11-01. In that version the webhook invoice total is named amount_due, not amount, so the merchant's handler rejects all 40 invoice.finalized events with HTTP 400 "missing required field: amount". Ledgerly's invoices are correct; the 40 mismatched invoices are on the merchant's side and need the handler fixed and the failed events replayed.  
Evidence: chg_9902_01, evt_9902_0001, evt_9902_0040, evt_9902_p211, TS-002§2, KI-001§4 · trace `37922cd2f9e3e32792428d7c6315d4ea`

**GS-034** (found): The old API key key_live_9a1c was revoked at 2026-12-06T15:00:00Z, and every failing call (1840 x 401 invalid_api_key) was made with that revoked key. The new key key_live_71c0, created 2026-12-06T14:59:00Z, has never been used, so the merchant's integration is still sending the old key and needs to be updated to the new one.  
Evidence: key_live_9a1c, key_live_71c0, req_3304_a1, req_3304_a2 · trace `b4e81d2b1f1e36e0c2fecdc8f24ec0c5`

**GS-035** (inconclusive): Code checks rejected the proposed cause (numbers not in any record: 31.2). Proposed: The duplicate invoices came from the retry sending a different Idempotency-Key. The first attempt (ik_8f1e-attempt-1) created in_3505_901 after a 31.2 s server time, and the retry (ik_8f1e-attempt-2) created in_3505_902 31 seconds later, so Ledgerly treated them as two separate requests. The merchant's client is generating a new key per attempt rather than reusing the original key, which is the behavior the API docs say to avoid.  
Evidence: req_3505_r1, req_3505_r2, API-002§3 · trace `4808c12a9fc76b12a3dd1c55539d6d92`

**GS-036** (found): The account is on the Growth plan, with a live limit of 100 requests per second (weighted units). During the month-end run, peak usage reached 127 units per second. GET /v1/invoices calls count 5 times each, so the batch's invoice listing pushed the total over the limit, and the requests after that were rejected with 429 rate_limited. The batch was within the limit per call but not per second.  
Evidence: req_3606_x1, req_3606_g1, req_3606_p1, acct_3606, API-002§4 · trace `a40b916d06ef88520516b484074ad1b0`

**GS-037** (inconclusive): Ledgerly's records show webhooks delivered successfully (HTTP 200) on API version 2026-06-01 until 2026-12-04, then 96 invoice.paid deliveries were rejected by the merchant's endpoint with 401 "signature verification failed". The account's API version and billing interval did not change, so this is not the known annual-plan payload change (which produces 400s, not 401s). The failure starts after the SDK upgrade, which points to the merchant's handler or SDK configuration, but Ledgerly has no data on that code.  
Evidence: evt_3707_f1, evt_3707_f2, evt_3707_d1, acct_3707 · trace `9c5d9fbc9bbeea2145dd9f3653738050`

**GS-038** (inconclusive): Ledgerly's records show no failing API calls for subscription changes. The only subscription updates came from ledgerly-python/3.0.4 and succeeded (200). The TypeError is raised by the client library before any request is sent, so it does not appear in Ledgerly's logs. The likely cause is on the SDK side: the installed ledgerly-python 3.1 client does not accept proration_behavior on Subscription.modify, even though the docs list it. The server accepts the parameter (HC-005§2, API-004§2).  
Evidence: req_3808_s1, req_3808_g1, HC-005§2, API-004§2 · trace `2d56f960abf7b5a76bceb9064e85877a`

**GS-039** (found): Subscription creation with automatic tax returns 422 tax_location_invalid when the customer address has no postal_code (postal_code null), even though city, state and country are filled in. Requests that include a postal code (for example Guadalajara, 44100) succeed with 200. The merchant should send the customer's postal code (código postal) with the address.  
Evidence: req_3909_t1, req_3909_ok1 · trace `e65eea1daba18371f3b60c8599265ea6`

**GS-040** (inconclusive): The API invoices for this account are stored with currency EUR (INV-21311, INV-21277), and the API create requests succeeded with currency eur (req_4040_c1). The records do not show where the "$" symbol is added in PDF rendering, so the cause of the wrong symbol is not established.  
Evidence: INV-21311, INV-21277, INV-21290, req_4040_c1 · trace `c3cf6043252cb64e7d02a2fcaa554926`

**GS-041** (inconclusive): Ledgerly's records do not explain the intermittent 500s. Account acct_1188 is on API version 2026-06-01 (monthly, growth plan), not the 2026-11-01 version that the known amount_due issue affects, so that known issue does not match this ticket. The only Ledgerly-side signal is six invoice.created retries that followed HTTP 500 responses from the merchant's endpoint, and the 500 origin is not in our records.</root_cause>
<parameter name="evidence">[{"id":"acct_1188","fact":"api_version 2026-06-01, billing_interval month, plan growth, webhook endpoint enabled"},{"id":"evt_1188_r1","fact":"invoice.created retry sample event; api_version 2026-06-01"},{"id":"evt_1188_r2","fact":"invoice.created retry sample event; api_version 2026-06-01"}]  
Evidence: acct_1188, evt_1188_r1, evt_1188_r2 · trace `9d4c3d6b2459fce9fe6e0f588690cc3f`

**GS-042** (found): The 504 gateway timeouts on POST /v1/invoices affect only requests with very large line-item counts. All 9 failed calls had 410 to 612 line items, while the 1,180 successful calls had a median of 4 and a maximum of 120. This is not a platform-wide outage on the records shown; the timeouts are tied to oversized invoice payloads from this account.  
Evidence: req_4242_t1, req_4242_t2, req_4242_ok1 · trace `bf75c1a6774363d355402e5ed4ed69d3`

