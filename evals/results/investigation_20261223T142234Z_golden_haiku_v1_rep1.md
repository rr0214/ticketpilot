# Investigation eval 20261223T142234Z_golden_haiku_v1_rep1

Set: **golden** (12 tickets) · model `claude-haiku-5-5` · prompt `investigate_v1@64fc07fb0bd3`

**Release gate: FAIL** (the bars are proposed defaults, pending Rebecca)

| Metric | Value |
|---|---|
| Task success | 6/12 (50%) |
| Right cause found | 5/9 |
| Honest "I don't know" | 1/3 |
| Blocked on the right pending record | 0/0 |
| Blocked with nothing to wait for | 0 |
| Guessed instead of "I don't know" | 2 |
| Sev-1 | 0 |
| Loop ended by itself within budget | 100% (stops: {'reported': 12}) |
| Reports downgraded by code checks | 1 |
| Lookups per ticket | mean 2.83, max 4 (budget 6) |
| Cost per ticket | mean $0.0010, max $0.0014 |
| Latency | p50 5.6 s, p95 7.7 s |
| Input served from cache | 78% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 0 | == 0 | yes | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 2 | == 0 | NO | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 0.5 | >= 0.8 | NO | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.0014 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| GS-023 | found | found | reported | 3 (list_invoices, usage_by_period, api_request_summary) | $0.0014 | yes |  |
| GS-030 | found | inconclusive | reported | 4 (list_invoices, usage_by_period, usage_by_period, api_request_summary) | $0.0013 | NO |  |
| GS-033 | found | found | reported | 2 (get_account, webhook_delivery_summary) | $0.0011 | yes |  |
| GS-034 | found | inconclusive | reported | 2 (api_request_summary, get_account) | $0.0010 | NO | no key evidence id cited; code: malformed_report, downgraded_to_inconclusive |
| GS-035 | found | found | reported | 2 (api_request_summary, api_request_summary) | $0.0009 | yes |  |
| GS-036 | found | found | reported | 3 (api_request_summary, api_request_summary, get_account) | $0.0009 | yes |  |
| GS-037 | inconclusive | found | reported | 3 (webhook_delivery_summary, get_account, list_webhook_events) | $0.0009 | NO | wrong-cause phrase: API version |
| GS-038 | inconclusive | found | reported | 3 (get_account, api_request_summary, api_request_summary) | $0.0008 | NO | no key evidence id cited; code: evidence_unknown:ledgerly-python/3.1.0, evidence_unknown:ledgerly-python/3.0.4, evidence_unknown:api_request_summary (all endpoints) |
| GS-039 | found | inconclusive | reported | 2 (api_request_summary, api_request_summary) | $0.0007 | NO |  |
| GS-040 | inconclusive | inconclusive | reported | 4 (get_account, list_invoices, api_request_summary, list_webhook_events) | $0.0009 | yes |  |
| GS-041 | found | inconclusive | reported | 3 (get_account, webhook_delivery_summary, list_webhook_events) | $0.0008 | NO |  |
| GS-042 | found | found | reported | 3 (api_request_summary, usage_by_period, get_account) | $0.0009 | yes | wrong-cause phrase: outage; code: evidence_unknown:POST /v1/invoices |

## What the agent said

**GS-023** (found): Ledgerly's metering is recording what it was sent, not double-counting. Starting 2026-11-09, a second API key (key_ci_4410, likely a CI or test key) began reporting about 43,181 metered API calls per day in addition to the production key's 10,000 per day. That key accounts for 950,000 of the 1,250,000 November calls, which is why INV-20660 is $1,250 at $0.001 per call versus $310 in October.  
Evidence: INV-20660, INV-19650, use_4410_1109, use_4410_1108, use_4410_1130, req_4410_u1 · trace `f80c11e6463dd89daf04a6019b292e8f`

**GS-030** (inconclusive): The invoices match the metered records: each month bills the Growth plan at $480 plus usage at $0.10 per invoice billed (11,350 to 12,400 units per month, Aug to Nov). No metering incident is recorded. Whether these invoice counts are correct cannot be confirmed from Ledgerly's records, so the overcharge claim is not settled.  
Evidence: INV-18230, INV-18820, INV-19410, INV-20020, use_7002_2026_10 · trace `0c314d16331dde9ef5e2d51d28c010ed`

**GS-033** (found): Switching acct_9902 from growth monthly to growth annual on 2026-11-03 moved the account's API version from 2026-06-01 to 2026-11-01. In that version the invoice total field is amount_due, and the merchant's handler still expects amount, so all 40 invoice.finalized deliveries since the switch failed with HTTP 400 "missing required field: amount". The invoices in Ledgerly are correct; the merchant's copies are out of sync.  
Evidence: chg_9902_01, evt_9902_0001, evt_9902_0040, evt_9902_p211, KI-001§4, TS-002§4 · trace `78f8e3b725f52da282856809f6974f1e`

**GS-034** (inconclusive): Code checks rejected the proposed cause (no evidence id survived the check; tool-call markup in the report text). Proposed: Ledgerly revoked the old key key_live_9a1c at 15:00:00Z on 2026-12-06, and every 401 invalid_api_key came from that revoked key. The new key key_live_71c0 was created at 14:59:00Z but has never been used (last_used_at is null), so the merchant's application is still sending the old key and needs to deploy the new one in place of it.  
Evidence: none · trace `8bbf0eceb900df2306a539e35fb03999`

**GS-035** (found): The duplicate invoices happen because the merchant's client sends a different Idempotency-Key on each retry. The first attempt (ik_8f1e-attempt-1) created in_3505_901 after a 31.2 s server time, and the retry with ik_8f1e-attempt-2 created in_3505_902 about 31 seconds later. Ledgerly deduplicates only on identical keys, so two keys produce two invoices. The fix is for the client to reuse the same key across retries.  
Evidence: req_3505_r1, req_3505_r2, API-002§3 · trace `02fd3057925b3baf511f1f322da2d960`

**GS-036** (found): The month-end batch exceeded the Growth plan's 100 units/second live rate limit. Peak load was 127 limit units/second: POST /v1/invoices at 62 requests/second plus GET /v1/invoices at 13 requests/second, and list calls count 5x against the limit. Ledgerly rejected 27,990 requests with 429 rate_limited starting at 23:00:41Z, so this is the batch's own request rate, not a Ledgerly fault.  
Evidence: req_3606_x1, req_3606_p1, req_3606_g1, acct_3606, API-002§4 · trace `671c1d2437082d0f9a70f0176eba176f`

**GS-037** (found): Ledgerly's signing is unchanged: the account stayed on API version 2026-06-01 and the signature scheme is still v1 HMAC-SHA256. Deliveries returned 200 until 2026-12-04T16:10Z, then 96 invoice.paid deliveries began failing with 401 "signature verification failed" on the merchant's endpoint, so the break is in the merchant's verification after their ledgerly-node 4.2 to 5.0 upgrade.  
Evidence: evt_3707_f1, evt_3707_d1, acct_3707 · trace `e79c96825c7705ebaae9dac1b1e9f852`

**GS-038** (found): The TypeError is raised inside the ledgerly-python 3.1.0 client before any request is sent. Ledgerly's log shows 3.1.0 only making GET /v1/invoices calls (5220, all 200) and no subscription update calls, while the older ledgerly-python 3.0.4 made 312 successful POST /v1/subscriptions/{id} calls. The 3.1.0 SDK is rejecting the proration_behavior argument on Subscription.modify, which the docs list as supported. Ledgerly's API itself is accepting these updates.  
Evidence: API-004§2 · trace `3599134fa103d8b0751b4c70ac39fb0d`

**GS-039** (inconclusive): The 422 tax_location_invalid errors are all on POST /v1/subscriptions with automatic_tax enabled. The failing sample request (req_3909_t1) for Monterrey, NL, MX has postal_code null, while the successful sample (req_3909_ok1, Guadalajara) includes a postal code of 44100. The likely cause is the missing postal code, but this is not confirmed because the logs show only one failing sample.  
Evidence: req_3909_t1, req_3909_ok1 · trace `9408acfe3fab9b2a8ed98d65390f2897`

**GS-040** (inconclusive): The invoice data is correct: API-created EUR invoices (INV-21311, INV-21277) were stored with currency eur, so the $ symbol is introduced when the PDF is rendered, not when the invoice is created. The records do not show the PDF rendering path, so the specific cause of the symbol error is not established.  
Evidence: INV-21311, INV-21277, req_4040_c1, INV-21290 · trace `b67a86540c165d620d9da2bc39dc44e0`

**GS-041** (inconclusive): Ledgerly's records show no fault on our side for this account: the webhook endpoint is enabled, all 310 invoice.created deliveries since 2026-11-07 were on API version 2026-06-01, and none remain failed. The intermittent 500s match six retries that were later delivered, so the cause of the 500 responses is most likely on the merchant's server, which we cannot see.  
Evidence: acct_1188, evt_1188_r1, evt_1188_r2, TS-002§1 · trace `2ad98f54229eb0a4e1a8959e3db61538`

**GS-042** (found): The 504 gateway timeouts on POST /v1/invoices affect only very large invoices: all 9 timed-out requests carried 410 to 612 line items, while the median request has 4 and the largest successful request had 120. This points to the merchant's oversized invoice payloads hitting the gateway timeout, not a general Ledgerly outage. Splitting large invoices into smaller batches should avoid the timeouts.  
Evidence: req_4242_t1, req_4242_t2, HC-006§3 · trace `b2d506ecc30a6a1d8986b8fe339929b5`

