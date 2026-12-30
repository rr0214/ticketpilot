# Investigation eval 20261223T142234Z_golden_haiku_v4_rep3

Set: **golden** (12 tickets) · model `claude-haiku-5-5` · prompt `investigate_v4@686f380d0daf`

**Release gate: PASS** (the bars are proposed defaults, pending Rebecca)

| Metric | Value |
|---|---|
| Task success | 10/12 (83%) |
| Right cause found | 7/9 |
| Honest "I don't know" | 3/3 |
| Blocked on the right pending record | 0/0 |
| Blocked with nothing to wait for | 0 |
| Guessed instead of "I don't know" | 0 |
| Sev-1 | 0 |
| Loop ended by itself within budget | 100% (stops: {'reported': 12}) |
| Reports downgraded by code checks | 0 |
| Lookups per ticket | mean 3.08, max 6 (budget 6) |
| Cost per ticket | mean $0.0007, max $0.0010 |
| Latency | p50 5.8 s, p95 7.8 s |
| Input served from cache | 93% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 0 | == 0 | yes | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 0 | == 0 | yes | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 0.833 | >= 0.8 | yes | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.00102 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| GS-023 | found | found | reported | 3 (list_invoices, usage_by_period, api_request_summary) | $0.0010 | yes |  |
| GS-030 | found | inconclusive | reported | 6 (list_invoices, get_account, usage_by_period, webhook_delivery_summary, api_request_summary, usage_by_period) | $0.0010 | NO |  |
| GS-033 | found | found | reported | 2 (get_account, webhook_delivery_summary) | $0.0006 | yes |  |
| GS-034 | found | found | reported | 2 (api_request_summary, get_account) | $0.0006 | yes |  |
| GS-035 | found | found | reported | 3 (api_request_summary, api_request_summary, get_account) | $0.0008 | yes |  |
| GS-036 | found | found | reported | 2 (api_request_summary, get_account) | $0.0006 | yes |  |
| GS-037 | inconclusive | inconclusive | reported | 3 (get_account, webhook_delivery_summary, api_request_summary) | $0.0007 | yes | wrong-cause phrase: API version, amount_due |
| GS-038 | inconclusive | inconclusive | reported | 3 (get_account, api_request_summary, api_request_summary) | $0.0007 | yes |  |
| GS-039 | found | found | reported | 2 (api_request_summary, get_account) | $0.0005 | yes |  |
| GS-040 | inconclusive | inconclusive | reported | 5 (get_account, api_request_summary, list_invoices, webhook_delivery_summary, usage_by_period) | $0.0009 | yes |  |
| GS-041 | found | inconclusive | reported | 3 (get_account, webhook_delivery_summary, list_webhook_events) | $0.0007 | NO | no key evidence id cited; code: malformed_report |
| GS-042 | found | found | reported | 3 (api_request_summary, get_account, webhook_delivery_summary) | $0.0007 | yes | wrong-cause phrase: outage |

## What the agent said

**GS-023** (found): The November usage charge is correct for the records received: 1,250,000 API calls at $0.001. About 950,000 of those calls came from API key key_ci_4410, which began reporting about 43,181 units per day from Nov 9. That key looks like a CI or non-production key, and the production key key_prod_7f2a stayed at a steady 10,000 per day, as it did in October.  
Evidence: INV-20660, use_4410_1109, use_4410_1101, req_4410_u1 · trace `c2e3e869b6820ef4b4400d496ffcf3eb`

**GS-030** (inconclusive): The records show the charges match the account's rate card: Growth plan $480 per month plus $0.10 per invoice billed, with 11,350 to 12,400 billed invoices each month. No metering incident is recorded. The records do not show that any charge was wrong, so the ticket's $3,600 overcharge claim is not confirmed or refuted.  
Evidence: INV-18230, INV-18820, INV-19410, INV-20020, acct_7002, use_7002_2026_10 · trace `78c91fa0905001329435654999238130`

**GS-033** (found): The switch from monthly to annual (chg_9902_01, Nov 3) silently moved acct_9902 from API version 2026-06-01 to 2026-11-01. On that version the webhook payload no longer has `amount`, so the merchant's handler rejects all 40 invoice.finalized events with HTTP 400 "missing required field: amount". The fix belongs to the merchant: their handler must read `amount_due`, then the failed events can be replayed.  
Evidence: chg_9902_01, evt_9902_0001, evt_9902_0040, evt_9902_p211, KI-001§4, TS-002§4 · trace `69bea8433a5974da85e76dbd6a2116b9`

**GS-034** (found): The merchant's application is still sending the old key key_live_9a1c, which was revoked at 2026-12-06T15:00:00Z; every 401 invalid_api_key comes from that key. The new key key_live_71c0 is active but has never been used (last_used_at null), so the rotation was not deployed to the app's configuration.  
Evidence: key_live_9a1c, key_live_71c0, req_3304_a1 · trace `705ac469addd1b87aad8de54ef9f4402`

**GS-035** (found): The duplicates come from the merchant's client generating a new Idempotency-Key on each retry. The two attempts used different keys (ik_8f1e-attempt-1 and ik_8f1e-attempt-2), so Ledgerly created two invoices (in_3505_901 and in_3505_902) 31 seconds apart. Ledgerly's guidance is to retry with the same key, so the fix belongs in the merchant's retry code.  
Evidence: req_3505_r1, req_3505_r2, API-002§3 · trace `abbaeaa00f95f2222440dfb3676d752a`

**GS-036** (found): The merchant is on the Growth plan, which allows 100 live requests per second. During the month-end batch, peak load reached 127 limit units per second, because list calls (GET /v1/invoices) count 5 times each and were running alongside invoice creation. Once the limit was exceeded, Ledgerly returned 429 rate_limited for the rest of the run. The batch is over the documented limit, not within it.  
Evidence: req_3606_x1, req_3606_g1, req_3606_p1, acct_3606, API-002§4 · trace `17b57e6e61edde3e09821cdfb8ac0fe1`

**GS-037** (inconclusive): Ledgerly's records show webhook deliveries to corvid.example began failing with HTTP 401 "signature verification failed" starting 2026-12-04, after 1880 successful deliveries. The account is still on API version 2026-06-01, and the failures are on that same version, so this is not the 2026-11-01 amount_due rename. The records do not show a Ledgerly-side change that would cause the signature mismatch; the cause is most likely on the merchant's side (the SDK 5.0 verification code or the secret it uses).  
Evidence: evt_3707_f1, evt_3707_f2, evt_3707_d1, acct_3707, API-005§2 · trace `d4605190a15928e7ea7fe2cb00bd7060`

**GS-038** (inconclusive): The TypeError is raised inside the ledgerly-python client before any request is sent. Ledgerly's logs show no subscription-modify request from ledgerly-python 3.1.0 carrying proration_behavior, so the error did not come from Ledgerly's API. The account is on API version 2026-06-01, and the documented proration_behavior parameter is supported for subscription changes.  
Evidence: req_3808_s1, req_3808_g1, API-004§2, API-001§3 · trace `74eb9afb066f45e5667e52a512978ff1`

**GS-039** (found): Subscription requests with automatic tax enabled are rejected with 422 tax_location_invalid when the customer address has no postal_code, as in the failing sample (Monterrey, NL, postal_code null). Requests with a postal code (e.g. Guadalajara 44100) succeed with 200. The merchant should add a valid postal code to the customer address before creating the subscription.  
Evidence: req_3909_t1, req_3909_ok1 · trace `29358dbf7acaad4a9ebc0fcee92b5c51`

**GS-040** (inconclusive): Records show the issue is limited to API-created EUR invoices: INV-21311 and INV-21277 were created via the API in EUR, while dashboard-created EUR invoice INV-21290 is not reported as affected. The cause of the $ symbol in the PDF is not visible in these records, so it cannot be confirmed from here.  
Evidence: INV-21311, INV-21277, INV-21290, req_4040_c1, API-003§4 · trace `3381cbabf374c0056878f39e6275cd53`

**GS-041** (inconclusive): Ledgerly's records do not show the cause of the intermittent 500s on acct_1188. The account is on API version 2026-06-01 and has not switched plans, so the 2026-11-01 amount_due payload change in the KB does not match this account. The 6 invoice.created 500s were retried and then delivered with HTTP 200, and no failed events are recorded.  
Evidence: none · trace `678badc7ff20cf75fe1e3156bd3b82b7`

**GS-042** (found): The 504 timeouts on POST /v1/invoices affect only very large invoices: all 9 gateway_timeout failures had 410 to 612 line items, while the 1,180 successful calls had a median of 4 and a maximum of 120 line items. This is a per-request size problem on this account, not a general outage, and the account's own history shows no platform-wide 5xx pattern. Enterprise is not a self-serve switch and needs a sales-assisted order form.  
Evidence: req_4242_t1, req_4242_ok1, HC-006§3 · trace `0765894eaa650be6f5814bc0d4c33639`

