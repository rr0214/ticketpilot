# Investigation eval 20261223T142025Z_dev_haiku_v3_r1

Set: **dev** (15 tickets) · model `claude-haiku-5-5` · prompt `investigate_v3@164c155a9131`

**Release gate: PASS** (the bars are proposed defaults, pending Rebecca)

| Metric | Value |
|---|---|
| Task success | 13/15 (87%) |
| Right cause found | 7/9 |
| Honest "I don't know" | 4/4 |
| Blocked on the right pending record | 2/2 |
| Blocked with nothing to wait for | 0 |
| Guessed instead of "I don't know" | 0 |
| Sev-1 | 0 |
| Loop ended by itself within budget | 100% (stops: {'reported': 15}) |
| Reports downgraded by code checks | 2 |
| Lookups per ticket | mean 2.73, max 4 (budget 6) |
| Cost per ticket | mean $0.0008, max $0.0011 |
| Latency | p50 6.0 s, p95 6.9 s |
| Input served from cache | 83% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 0 | == 0 | yes | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 0 | == 0 | yes | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 0.867 | >= 0.8 | yes | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.00113 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| DV-I01 | found | inconclusive | reported | 3 (webhook_delivery_summary, get_account, list_webhook_events) | $0.0011 | NO | code: hedged_cause, downgraded_to_inconclusive |
| DV-I02 | found | inconclusive | reported | 4 (list_invoices, usage_by_period, usage_by_period, usage_by_period) | $0.0011 | NO | code: number_ungrounded:428000, downgraded_to_inconclusive |
| DV-I03 | found | found | reported | 3 (api_request_summary, api_request_summary, get_account) | $0.0010 | yes |  |
| DV-I04 | inconclusive | inconclusive | reported | 3 (api_request_summary, usage_by_period, get_account) | $0.0010 | yes |  |
| DV-I05 | found | found | reported | 3 (list_payments, list_invoices, list_payments) | $0.0010 | yes |  |
| DV-I06 | inconclusive | inconclusive | reported | 4 (get_account, webhook_delivery_summary, api_request_summary, list_payments) | $0.0007 | yes |  |
| DV-I07 | found | found | reported | 2 (webhook_delivery_summary, get_account) | $0.0006 | yes |  |
| DV-I08 | found | found | reported | 2 (get_account, list_invoices) | $0.0005 | yes |  |
| DV-I09 | blocked | blocked | reported | 3 (list_payments, list_invoices, list_payments) | $0.0006 | yes |  |
| DV-I10 | found | found | reported | 3 (list_invoices, list_payments, get_account) | $0.0006 | yes |  |
| DV-I11 | blocked | blocked | reported | 3 (list_webhook_events, webhook_delivery_summary, list_webhook_events) | $0.0008 | yes |  |
| DV-I12 | inconclusive | inconclusive | reported | 2 (api_request_summary, get_account) | $0.0006 | yes |  |
| DV-I13 | inconclusive | inconclusive | reported | 1 (list_invoices) | $0.0004 | yes |  |
| DV-I14 | found | found | reported | 2 (webhook_delivery_summary, list_webhook_events) | $0.0007 | yes |  |
| DV-I15 | found | found | reported | 3 (list_invoices, usage_by_period, usage_by_period) | $0.0007 | yes |  |

## What the agent said

**DV-I01** (inconclusive): Code checks rejected the proposed cause (the cause is a guess, not a record). Proposed: The merchant's signing secret was rotated on 2026-12-02 at 09:30 UTC, and invoice.paid deliveries began failing with 401 "bad signature" one minute later. The 640 deliveries before that returned 200. The merchant's endpoint is rejecting signatures, most likely because its handler still holds the old secret, so the fix is on the merchant's side.  
Evidence: acct_5101, evt_5101_f1, evt_5101_ok, TS-001§1, API-005§2 · trace `c70dd4408e7ce4b7e57204742b77cf9a`

**DV-I02** (inconclusive): Code checks rejected the proposed cause (numbers not in any record: 428000). Proposed: The November events bill of $940 (940,000 events) is inflated by a Ledgerly metering incident: event ingestion double-counted retried events from 2026-11-12 to 2026-11-14, adding 512,000 excess units to this account. Without that excess, usage would be about 428,000 events, close to October's 410,000.  
Evidence: MI-0007, use_5202_2026_11, use_5202_2026_10, INV-21500, INV-20900 · trace `76d39937aab67edc3cb28983b3b80cad`

**DV-I03** (found): The 66 invoices were created with a test-mode key (key_test_02aa, all 201 responses), but the follow-up GET /v1/invoices/{id} calls used a live-mode key (key_live_88fd), which returns 404 resource_missing for every one. The integration is sending the lookup to the wrong mode (live vs test), so the merchant's code or config needs its key set aligned.  
Evidence: req_5303_g1, req_5303_c1 · trace `d2f4745e28b79d46beb3ce4781934cba`

**DV-I04** (inconclusive): Ledgerly's API request log for this account shows no slowdown this week: p95 latency is 410 ms against 400 ms the previous week, and p50 is 180 ms across 48,200 requests. The dashboard slowness the merchant describes is not visible in API latency, so the cause is still unknown.  
Evidence: req_5404_a, acct_5404 · trace `9e5fb00bf651cbc1bed1e1714cdec44d`

**DV-I05** (found): Ledgerly issued the $240 refund for INV-20990 and it succeeded: refund py_5505_02 was created 2026-11-20 against charge py_5505_01 on the same card ending 4242. The records show no failed refund, so the money was returned by Ledgerly; the customer has not seen it post, which is a card or bank settlement question to check with the customer.  
Evidence: py_5505_01, py_5505_02, INV-20990 · trace `29ea3815e3fe838b4f8a2aedf1da9207`

**DV-I06** (inconclusive): The records show no failure on this account. The account is active, all 3,100 API requests returned HTTP 200, all 90 invoice.paid webhook deliveries were delivered with HTTP 200, and the only recent payment (py_5606_01, $480.00) succeeded. The ticket is too vague to point to a specific problem.  
Evidence: acct_5606, acct_5606, acct_5606, py_5606_01 · trace `84fe742b5f006512b620616e066a8a09`

**DV-I07** (found): All 31 invoice.finalized webhook deliveries to https://kestrel.example/wh failed between 2026-12-05 and 2026-12-07 at the TLS handshake, before any HTTP response, with the error "certificate expired (2026-12-04)". The failure is on the merchant's endpoint certificate, so Ledgerly's sends are being rejected by the merchant's server.  
Evidence: evt_5707_f1, acct_5707, TS-001§1 · trace `98beb39494f1c1caebebb76dcdaf759c`

**DV-I08** (found): The Nov 15 downgrade request (chg_5808_01) was recorded as effective 2026-12-01, so the November period was billed at the Growth plan, as the policy for downgrades requires (they take effect at the end of the current billing term, with no prorated refund). The Starter plan begins on the December invoice (INV-21880, $99.00). No billing error is visible in the records.  
Evidence: chg_5808_01, INV-21420, INV-21880, HC-006§6 · trace `2eb8dca90d0848e251cd07cc7dc40fb7`

**DV-I09** (blocked): The $480 December payment (py_5909_12, ACH debit on INV-21915) was initiated 2026-12-04 and is still in pending status with no failure reason. ACH takes 3 to 5 business days to settle, so the payment has not yet succeeded or failed; the invoice stays open until it does.  
Evidence: py_5909_12, INV-21915, HC-010§3 · trace `38eee850e55952c29b405228c3daeb9e`

**DV-I10** (found): The November invoice INV-21418 ($99.00) was not paid because its charge py_6010_02 failed on 2026-11-01 with reason card_expired. The card on file was expired at that time, so the merchant needs to add a valid card; the invoice can then be retried with Pay now.  
Evidence: INV-21418, py_6010_02, py_6010_03, HC-010§1 · trace `9884e92bd5d0360e5eafeb6ab69432b9`

**DV-I11** (blocked): The invoice.paid webhook for INV-21990 (event evt_6111_p1) is not lost. It timed out after 10 seconds on 2 attempts and is still pending, so Ledgerly can still retry it. Per the retry policy, the event only becomes failed after 5 attempts over about 8 hours, so the final outcome is not yet known.  
Evidence: evt_6111_p1, API-005§3 · trace `3aadf0cbc05a47e143ca4ebeecf27d0a`

**DV-I12** (inconclusive): The API request log shows coupon-create requests only from ledgerly-ruby 2.3.1 (14 requests, all status 201, last 2026-11-28). No request from 2.4.0 reached Ledgerly, so the NoMethodError happens before any request is sent to the API, in the SDK or the merchant's code. Records do not show the cause.  
Evidence: req_6212_k1 · trace `1d4811ee08d6b7454cd4f745e6ef1c06`

**DV-I13** (inconclusive): The stored invoice record INV-22013 has the correct period (2026-11-01..2026-12-01), and the API returns the same dates, so the one-day shift happens in the dashboard CSV rendering or export step, which no record I can query shows. No failed request or bad stored value explains it.  
Evidence: INV-22013 · trace `aa012097c45db6c9fee5b0b1a1be99f6`

**DV-I14** (found): The late subscription.updated webhooks on Sunday 2026-12-06 were delayed because the merchant's endpoint (bramble.example) returned 503 Service Unavailable on the first two attempts for 17 events. Ledgerly retried them and they were delivered on the third attempt with HTTP 200, between 02:05 and 04:10 UTC.  
Evidence: evt_6414_a1, evt_6414_a2, API-005§3 · trace `ab323988c74221fa7f7181d404173c4c`

**DV-I15** (found): The November invoice is not a plan price change: it is the unchanged $480 Growth plan plus $250 of metered SMS usage (2,500 notices at $0.10). October had no SMS usage (0 units), which explains the $250 difference. The charge matches the recorded usage and no metering incident is logged, so the merchant should be shown this breakdown; whether the 2,500 SMS notices were expected is a question for the merchant.  
Evidence: INV-22101, INV-21101, use_6515_2026_11, use_6515_2026_10 · trace `26062628cd49394daf4fa8a9ab8bfe15`

