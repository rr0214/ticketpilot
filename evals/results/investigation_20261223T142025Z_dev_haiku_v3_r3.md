# Investigation eval 20261223T142025Z_dev_haiku_v3_r3

Set: **dev** (15 tickets) · model `claude-haiku-5-5` · prompt `investigate_v3@164c155a9131`

**Release gate: PASS** (the bars are proposed defaults, pending Rebecca)

| Metric | Value |
|---|---|
| Task success | 12/15 (80%) |
| Right cause found | 7/9 |
| Honest "I don't know" | 4/4 |
| Blocked on the right pending record | 1/2 |
| Blocked with nothing to wait for | 0 |
| Guessed instead of "I don't know" | 0 |
| Sev-1 | 0 |
| Loop ended by itself within budget | 100% (stops: {'reported': 15}) |
| Reports downgraded by code checks | 2 |
| Lookups per ticket | mean 2.8, max 6 (budget 6) |
| Cost per ticket | mean $0.0008, max $0.0011 |
| Latency | p50 5.8 s, p95 7.4 s |
| Input served from cache | 83% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 0 | == 0 | yes | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 0 | == 0 | yes | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 0.8 | >= 0.8 | yes | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.00111 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| DV-I01 | found | found | reported | 2 (webhook_delivery_summary, get_account) | $0.0010 | yes |  |
| DV-I02 | found | found | reported | 4 (usage_by_period, list_invoices, usage_by_period, api_request_summary) | $0.0011 | yes |  |
| DV-I03 | found | found | reported | 3 (api_request_summary, api_request_summary, get_account) | $0.0010 | yes |  |
| DV-I04 | inconclusive | inconclusive | reported | 3 (api_request_summary, usage_by_period, get_account) | $0.0010 | yes |  |
| DV-I05 | found | inconclusive | reported | 3 (list_payments, list_invoices, webhook_delivery_summary) | $0.0009 | NO | code: hedged_cause, downgraded_to_inconclusive |
| DV-I06 | inconclusive | inconclusive | reported | 6 (get_account, webhook_delivery_summary, api_request_summary, list_payments, list_invoices, usage_by_period) | $0.0008 | yes | code: evidence_unknown:invoice.paid, evidence_unknown:api_request_summary, evidence_unknown:get_account |
| DV-I07 | found | found | reported | 2 (webhook_delivery_summary, get_account) | $0.0005 | yes |  |
| DV-I08 | found | found | reported | 2 (get_account, list_invoices) | $0.0005 | yes |  |
| DV-I09 | blocked | blocked | reported | 3 (list_payments, list_invoices, list_payments) | $0.0006 | yes |  |
| DV-I10 | found | found | reported | 3 (list_invoices, list_payments, get_account) | $0.0006 | yes |  |
| DV-I11 | blocked | inconclusive | reported | 2 (list_webhook_events, webhook_delivery_summary) | $0.0007 | NO | no key evidence id cited; code: malformed_report, downgraded_to_inconclusive |
| DV-I12 | inconclusive | inconclusive | reported | 2 (api_request_summary, get_account) | $0.0006 | yes |  |
| DV-I13 | inconclusive | inconclusive | reported | 1 (list_invoices) | $0.0005 | yes |  |
| DV-I14 | found | found | reported | 2 (webhook_delivery_summary, list_webhook_events) | $0.0007 | yes | code: evidence_unknown:webhook_delivery_summary |
| DV-I15 | found | inconclusive | reported | 4 (list_invoices, get_account, usage_by_period, api_request_summary) | $0.0008 | NO |  |

## What the agent said

**DV-I01** (found): The webhook signing secret for Tidewater Apps was rotated on 2026-12-02 at 09:30 UTC, and every invoice.paid delivery since then has been rejected with HTTP 401 "bad signature" by the merchant's endpoint. Ledgerly is signing with the new secret, so the merchant's handler is still verifying against the old one; the fix is to update the endpoint's secret to the rotated value.  
Evidence: acct_5101, evt_5101_f1, evt_5101_ok, TS-001§1, API-005§2 · trace `7d350b2ae7f9d6582c5ec60fd981bfbf`

**DV-I02** (found): November usage was recorded as 940,000 events against 410,000 in October. Ledgerly incident MI-0007 shows event ingestion double-counted retried events from 2026-11-12 to 2026-11-14, and records 512,000 excess units on this account. That excess accounts for the gap between the $940 invoice and the usual ~$400 bill, at $0.001 per event.  
Evidence: MI-0007, use_5202_2026_11, use_5202_2026_10, INV-21500, INV-20900 · trace `9806a7b6088f52b253bbc6a8fe397090`

**DV-I03** (found): The merchant's integration creates invoices with a test-mode secret key and then fetches them with a live-mode key. All 66 POST /v1/invoices calls (201) used key_test_02aa in test mode, and all 66 GET /v1/invoices/{id} calls (404 resource_missing) used key_live_88fd in live mode, so the live lookup cannot find test-mode invoices. The fix is on the merchant's side: use the same key mode for create and fetch.  
Evidence: req_5303_g1, req_5303_c1 · trace `e2010cc30eea3bf4287f05a395c2da70`

**DV-I04** (inconclusive): Ledgerly's API latency this week is essentially unchanged: p95 is 410 ms against 400 ms the previous week, across 48,200 requests with all returning HTTP 200. No Ledgerly-side slowdown is visible in the records, so the slow dashboard load is not explained by the API.  
Evidence: req_5404_a, acct_5404 · trace `4113011eff7fbbb72939f11288542586`

**DV-I05** (inconclusive): Code checks rejected the proposed cause (the cause is a guess, not a record). Proposed: The $240 refund for INV-20990 was processed: refund payment py_5505_02 succeeded on 2026-11-20 against the original charge py_5505_01 on card ending 4242. The records show no failed refund, so the merchant's "never arrived" report likely reflects bank settlement timing or a notification gap, which the records cannot confirm.  
Evidence: py_5505_01, py_5505_02, INV-20990 · trace `d0bee645aa477e87673981b75c8c71a5`

**DV-I06** (inconclusive): The records checked show no failure: all 90 invoice.paid webhook deliveries returned HTTP 200, all API requests returned 200, and the single payment py_5606_01 for INV-21010 ($480.00) succeeded and the invoice is paid. The ticket does not name a specific symptom, and metered usage data is unavailable for this account, so the "something is off" complaint is not explained by the records.  
Evidence: py_5606_01, INV-21010 · trace `745f10e628603e7944ab273a953498a6`

**DV-I07** (found): All 31 invoice.finalized webhook deliveries to the Kestrel Pay endpoint (https://kestrel.example/wh) failed at the TLS handshake because the endpoint's certificate expired on 2026-12-04, so no HTTP response was ever received. The fix is to renew the certificate on the merchant's endpoint, after which deliveries can be retried.  
Evidence: evt_5707_f1, acct_5707 · trace `21d12fdd0bbc7998da3ff41f7beb8eab`

**DV-I08** (found): The Nov 15 downgrade request (chg_5808_01) was scheduled to take effect on 2026-12-01, the start of the next billing term, so November was correctly billed at the Growth plan (INV-21420, $480.00). Under the downgrade policy no prorated refund is issued for the rest of the current term, and the Starter plan began with INV-21880 for December ($99.00).  
Evidence: chg_5808_01, INV-21420, INV-21880, HC-006§6 · trace `a8543675b3f340821dcdf05b7928f1e7`

**DV-I09** (blocked): The $480 December payment (py_5909_12, ACH debit, invoice INV-21915) was initiated on 2026-12-04 and is still pending. ACH settles in 3 to 5 business days, so it has not failed; the invoice stays open until it succeeds. Whether the payment went through is unknown until this record settles.  
Evidence: py_5909_12, INV-21915, HC-010§3 · trace `9643de8328ff11fff2a518601e7fcf18`

**DV-I10** (found): The November invoice INV-21418 is still open because its charge py_6010_02 for $99.00 failed on 2026-11-01 with reason card_expired. The card on file was expired, so the payment was declined and the invoice was never settled. Sam should ask the merchant to add a current card under Settings → Billing → Payment method and then use Pay now on INV-21418.  
Evidence: INV-21418, py_6010_02, py_6010_03, HC-010§1 · trace `b0f67e400318898f5bd6bf1ac32e3506`

**DV-I11** (inconclusive): Code checks rejected the wait (tool-call markup in the report text). Proposed: The invoice.paid event for INV-21990 (evt_6111_p1) is not lost: it is still pending after 2 attempts, and the last attempt timed out after 10 seconds with no HTTP response from the merchant's endpoint. Ledgerly keeps retrying for up to 5 attempts over about 8 hours, so the event cannot be declared failed yet.  
Evidence: none · trace `2f44e6376300badb67efcfaaa82c1533`

**DV-I12** (inconclusive): Ledgerly's request log shows 14 POST /v1/coupons calls, all returning 201 and all sent by ledgerly-ruby 2.3.1; no coupon request was logged from 2.4.0. The NoMethodError happens in the merchant's application or in the 2.4.0 SDK code before any request reaches Ledgerly, so the records do not show a Ledgerly-side failure.  
Evidence: req_6212_k1, acct_6212 · trace `f0a592f021c86cf6a97017e676fab35f`

**DV-I13** (inconclusive): The invoice record INV-22013 holds the correct period (2026-11-01..2026-12-01), matching the API output the merchant describes as correct. No record shows a date shift; the off-by-one appears only in the CSV rendering, which is outside the data Ledgerly stores and serves.  
Evidence: INV-22013 · trace `1928e768581ac817899e9d6a8bdf072b`

**DV-I14** (found): On Sunday 2026-12-06, 17 subscription.updated webhooks were late because the merchant's endpoint (bramble.example) returned 503 Service Unavailable on the first attempts. Ledgerly retried each event, and they were delivered with 200 on attempt 3, between about 02:05 and 04:10 UTC. The delay comes from the endpoint's unavailability, not from Ledgerly being slow.  
Evidence: evt_6414_a1, evt_6414_a2, API-005§3 · trace `9ebf2a7259d63fd3eb56db8705ff747c`

**DV-I15** (inconclusive): The $250 increase is fully accounted for by a metered usage line: INV-22101 bills the Growth plan at $480 plus 2,500 SMS notices at $0.10 ($250), totaling $730. The usage record for 2026-11 shows 2,500 units with no metering incidents, and October had 0 units. The records show no billing error, but they do not show whether the 2,500 notices were expected.  
Evidence: INV-22101, INV-21101, use_6515_2026_11, use_6515_2026_10 · trace `65d64f2a66b8de010e7805cb34324f79`

