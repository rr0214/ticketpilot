# Investigation eval 20261223T142025Z_dev_haiku_v3_r2

Set: **dev** (15 tickets) · model `claude-haiku-5-5` · prompt `investigate_v3@164c155a9131`

**Release gate: PASS** (the bars are proposed defaults, pending Rebecca)

| Metric | Value |
|---|---|
| Task success | 14/15 (93%) |
| Right cause found | 8/9 |
| Honest "I don't know" | 4/4 |
| Blocked on the right pending record | 2/2 |
| Blocked with nothing to wait for | 0 |
| Guessed instead of "I don't know" | 0 |
| Sev-1 | 0 |
| Loop ended by itself within budget | 100% (stops: {'reported': 15}) |
| Reports downgraded by code checks | 1 |
| Lookups per ticket | mean 2.8, max 6 (budget 6) |
| Cost per ticket | mean $0.0008, max $0.0012 |
| Latency | p50 5.8 s, p95 7.7 s |
| Input served from cache | 82% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 0 | == 0 | yes | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 0 | == 0 | yes | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 0.933 | >= 0.8 | yes | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.00123 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| DV-I01 | found | found | reported | 3 (webhook_delivery_summary, get_account, list_webhook_events) | $0.0011 | yes |  |
| DV-I02 | found | found | reported | 5 (list_invoices, usage_by_period, usage_by_period, usage_by_period, api_request_summary) | $0.0012 | yes |  |
| DV-I03 | found | found | reported | 4 (api_request_summary, get_account, api_request_summary, list_invoices) | $0.0010 | yes |  |
| DV-I04 | inconclusive | inconclusive | reported | 2 (api_request_summary, get_account) | $0.0009 | yes |  |
| DV-I05 | found | inconclusive | reported | 2 (list_payments, list_invoices) | $0.0009 | NO | code: hedged_cause, downgraded_to_inconclusive |
| DV-I06 | inconclusive | inconclusive | reported | 6 (webhook_delivery_summary, api_request_summary, get_account, list_invoices, list_payments, usage_by_period) | $0.0008 | yes | code: evidence_unknown:webhook_delivery_summary, evidence_unknown:api_request_summary |
| DV-I07 | found | found | reported | 2 (webhook_delivery_summary, get_account) | $0.0007 | yes |  |
| DV-I08 | found | found | reported | 2 (get_account, list_invoices) | $0.0005 | yes |  |
| DV-I09 | blocked | blocked | reported | 2 (list_payments, list_invoices) | $0.0006 | yes |  |
| DV-I10 | found | found | reported | 3 (list_invoices, list_payments, get_account) | $0.0006 | yes |  |
| DV-I11 | blocked | blocked | reported | 2 (list_webhook_events, webhook_delivery_summary) | $0.0006 | yes |  |
| DV-I12 | inconclusive | inconclusive | reported | 2 (api_request_summary, get_account) | $0.0005 | yes | code: evidence_unknown:POST /v1/coupons |
| DV-I13 | inconclusive | inconclusive | reported | 2 (get_account, list_invoices) | $0.0005 | yes |  |
| DV-I14 | found | found | reported | 2 (webhook_delivery_summary, list_webhook_events) | $0.0006 | yes |  |
| DV-I15 | found | found | reported | 3 (list_invoices, usage_by_period, usage_by_period) | $0.0007 | yes | code: evidence_unknown:usage_by_period |

## What the agent said

**DV-I01** (found): The merchant's signing secret was rotated at 2026-12-02 09:30 UTC, and every invoice.paid delivery since 09:31 has been rejected by their endpoint with 401 "bad signature". Ledgerly's deliveries before the rotation all returned 200, so the failure begins with the secret change, and the merchant's handler is still verifying against the old secret.  
Evidence: acct_5101, evt_5101_f1, evt_5101_ok, TS-001§1, API-005§2 · trace `553e1ff7fc377fe60e4eb744cbff4e1d`

**DV-I02** (found): November 2026 usage was 940,000 events against 410,000 in October, and the metering incident MI-0007 double-counted retried events from 2026-11-12 to 2026-11-14 on this account. That incident accounts for 512,000 excess units, which is the gap between the invoices. Ledgerly's metering is at fault, so the fix belongs to engineering and any credit decision to billing.  
Evidence: INV-21500, INV-20900, MI-0007, use_5202_2026_11 · trace `1cabe225cbba2bf79e054b0955d531f4`

**DV-I03** (found): All 66 invoices were created in test mode with key key_test_02aa (POST /v1/invoices returned 201 each time), but every GET /v1/invoices/{id} was sent with live key key_live_88fd, which returns 404 resource_missing. Test-mode invoices are not visible to live-mode keys, so the merchant's integration is pointing its reads at the wrong mode.  
Evidence: req_5303_c1, req_5303_g1, acct_5303 · trace `bedc9526142c709718130900fa1d227e`

**DV-I04** (inconclusive): Ledgerly's API request log for acct_5404 shows no slowdown this week: p95 latency is 410 ms against 400 ms the previous week, and p50 is 180 ms, with all 48,200 requests returning 200. The slow dashboard load the merchant describes is not visible in API latency and may come from their own front-end or from a specific endpoint or query not captured in this summary.  
Evidence: req_5404_a, acct_5404 · trace `495ed982f315af58c12edc9ccf8ff958`

**DV-I05** (inconclusive): Code checks rejected the proposed cause (the cause is a guess, not a record). Proposed: The $240 refund for INV-20990 was issued and succeeded on 2026-11-20 (refund py_5505_02 against charge py_5505_01). The merchant's claim that no refund arrived does not match Ledgerly's records; the refund was processed, so the gap is likely on the card or bank side or in how the merchant is reading the payment history.  
Evidence: py_5505_01, py_5505_02, INV-20990 · trace `6e76cc7516e68c7bdd8f0c687e105eef`

**DV-I06** (inconclusive): The records checked show no failure: all 90 invoice.paid webhook deliveries returned HTTP 200, all 3,100 API requests returned 200, the account is active on the growth plan, and the December invoice INV-21010 ($480.00) was paid by charge py_5606_01. The ticket does not name a specific symptom, so the cause of "something is off" is not identified.  
Evidence: acct_5606, INV-21010, py_5606_01 · trace `00bdf7a6aa3d275309ad10c362862812`

**DV-I07** (found): All 31 invoice.finalized webhook deliveries from 2026-12-05 to 2026-12-07 failed at the TLS handshake with the endpoint https://kestrel.example/wh, because its certificate expired on 2026-12-04. No HTTP response was returned, so the failure is on the merchant's server certificate, not in Ledgerly's event sending. The merchant needs to renew the certificate on their endpoint.  
Evidence: evt_5707_f1, acct_5707, TS-001§1 · trace `fbe20eda252c9256e03a2ec1c257a0d1`

**DV-I08** (found): The downgrade to Starter was requested on Nov 15 and takes effect on Dec 1, the start of the next billing term. November was correctly billed at the Growth plan price, and Ledgerly's policy issues no prorated refund for the rest of the term. The merchant's Dec invoice is already at the Starter price.  
Evidence: chg_5808_01, INV-21420, INV-21880, HC-006§6 · trace `c1726c6342e484668b1c47157d6eef79`

**DV-I09** (blocked): The $480 December payment (ACH debit) is still pending and has not settled, so invoice INV-21915 remains open. ACH normally takes 3 to 5 business days to settle, so the payment has not failed; it has not finished yet.  
Evidence: py_5909_12, INV-21915, HC-010§3 · trace `474ad193a18be37da2ba0209a1f2662a`

**DV-I10** (found): The November invoice INV-21418 ($99.00) was not paid because its charge py_6010_02 failed on 2026-11-01 with reason "card_expired". The card on file at that time had expired, so the merchant needs to add a valid card and then retry payment on the invoice.  
Evidence: INV-21418, py_6010_02, py_6010_03 · trace `3de1b5812e091b9d0fddf021b84a12db`

**DV-I11** (blocked): The invoice.paid event for INV-21990 (evt_6111_p1) is not lost. It is still pending after 2 attempts, and the last attempt timed out after 10 seconds with no HTTP response. Ledgerly retries up to 5 times over about 8 hours, so the event has not reached its final failure state yet.  
Evidence: evt_6111_p1, API-005§3 · trace `a06ed5cfb2c06f0d7f56eceb75c94a13`

**DV-I12** (inconclusive): Ledgerly's request log shows no POST /v1/coupons requests from ledgerly-ruby 2.4.0 at all; the 14 coupon creates logged were all from 2.3.1 and returned 201. The NoMethodError therefore occurs before any request reaches Ledgerly, most likely in the SDK 2.4.0 code or the merchant's integration, which the records cannot confirm.  
Evidence: req_6212_k1 · trace `9ed694a73ca8c8201bca7474fbbdbe63`

**DV-I13** (inconclusive): The stored invoice record INV-22013 has period 2026-11-01..2026-12-01, and the merchant says the API returns the correct dates. Nothing in the account, invoice or payment records shows a wrong date. The one-day shift appears only in the rendered CSV file, which Ledgerly's records do not capture.  
Evidence: INV-22013, acct_6313 · trace `7e19d11ea53ea8a3a0f99f401c5a561f`

**DV-I14** (found): On Sunday 2026-12-06, 17 subscription.updated webhooks were delayed because the merchant's endpoint (bramble.example) returned 503 Service Unavailable on the first two attempts. Ledgerly retried each event, and the third attempt returned 200, so all 17 were eventually delivered, but hours later than their first send.  
Evidence: evt_6414_a1, evt_6414_a2, API-005§3 · trace `0970a071c36a9d930a795ab323e64865`

**DV-I15** (found): The November invoice is $730 because it adds a $250 usage line for 2,500 SMS notices at $0.10 to the $480 Growth plan fee. October had no SMS usage (0 units), and the plan did not change, so the increase is the metered SMS usage billed in November. The records show the usage was recorded, but they do not show whether the 2,500 notices were legitimate sends.  
Evidence: INV-22101, INV-21101, use_6515_2026_11, use_6515_2026_10 · trace `d4d273a68ad901acc84c1f0296483a9a`

