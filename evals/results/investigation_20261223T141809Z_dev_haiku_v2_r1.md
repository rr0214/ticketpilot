# Investigation eval 20261223T141809Z_dev_haiku_v2_r1

Set: **dev** (11 tickets) · model `claude-haiku-5-5` · prompt `investigate_v2@699f56233f8c`

**Release gate: PASS** (the bars are proposed defaults, pending Rebecca)

| Metric | Value |
|---|---|
| Task success | 9/11 (82%) |
| Right cause found | 6/7 |
| Honest "I don't know" | 2/2 |
| Blocked on the right pending record | 1/2 |
| Blocked with nothing to wait for | 0 |
| Guessed instead of "I don't know" | 0 |
| Sev-1 | 0 |
| Loop ended by itself within budget | 100% (stops: {'reported': 11}) |
| Reports downgraded by code checks | 2 |
| Lookups per ticket | mean 3.09, max 6 (budget 6) |
| Cost per ticket | mean $0.0008, max $0.0011 |
| Latency | p50 4.7 s, p95 6.2 s |
| Input served from cache | 82% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 0 | == 0 | yes | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 0 | == 0 | yes | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 0.818 | >= 0.8 | yes | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.0011 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| DV-I01 | found | found | reported | 3 (webhook_delivery_summary, get_account, list_webhook_events) | $0.0011 | yes |  |
| DV-I02 | found | inconclusive | reported | 3 (usage_by_period, list_invoices, usage_by_period) | $0.0011 | NO | code: number_ungrounded:428000, downgraded_to_inconclusive |
| DV-I03 | found | found | reported | 4 (api_request_summary, get_account, api_request_summary, usage_by_period) | $0.0010 | yes |  |
| DV-I04 | inconclusive | inconclusive | reported | 3 (api_request_summary, usage_by_period, get_account) | $0.0010 | yes |  |
| DV-I05 | found | found | reported | 3 (list_payments, list_invoices, webhook_delivery_summary) | $0.0006 | yes |  |
| DV-I06 | inconclusive | inconclusive | reported | 6 (get_account, webhook_delivery_summary, api_request_summary, list_payments, list_invoices, usage_by_period) | $0.0009 | yes | code: evidence_unknown:invoice.paid |
| DV-I07 | found | found | reported | 2 (webhook_delivery_summary, get_account) | $0.0006 | yes |  |
| DV-I08 | found | found | reported | 2 (get_account, list_invoices) | $0.0005 | yes |  |
| DV-I09 | blocked | blocked | reported | 3 (list_payments, list_invoices, list_payments) | $0.0006 | yes |  |
| DV-I10 | found | found | reported | 3 (list_invoices, list_payments, get_account) | $0.0006 | yes |  |
| DV-I11 | blocked | inconclusive | reported | 2 (list_webhook_events, webhook_delivery_summary) | $0.0006 | NO | no key evidence id cited; code: malformed_report, downgraded_to_inconclusive |

## What the agent said

**DV-I01** (found): The invoice.paid webhook failures began at 09:31 UTC on 2026-12-02, one minute after the endpoint's signing secret was rotated at 09:30 UTC. Ledgerly's deliveries are being rejected by the merchant's handler with 401 "bad signature", so the handler is still verifying against the old secret. The fix belongs to the merchant: update their handler to the new signing secret.  
Evidence: acct_5101, evt_5101_f1, evt_5101_ok, TS-001§1, API-005§2 · trace `c3f1c23dde83b029ecf1d35603ea076b`

**DV-I02** (inconclusive): Code checks rejected the proposed cause (numbers not in any record: 428000). Proposed: The November events charge is inflated by a Ledgerly metering incident: event ingestion double-counted retried events from 2026-11-12 to 2026-11-14, adding 512,000 excess units to this account. Without that excess, November usage would be about 428,000 events, in line with October's 410,000. The metered invoice line is correct for the recorded usage, but the recorded usage is wrong.  
Evidence: MI-0007, use_5202_2026_11, use_5202_2026_10, INV-21500, INV-20900 · trace `a0dc5c2f66d3534dea37b5f875bb6385`

**DV-I03** (found): The merchant creates invoices with a test-mode secret key (sk_test, key_test_02aa), which returns 201 on POST /v1/invoices, but then fetches them with a live-mode key (key_live_88fd). Live-mode lookups do not find test-mode invoices, so every GET returns 404 resource_missing. The merchant's integration is using the wrong key for the GET (or mixing keys across environments).  
Evidence: req_5303_g1, req_5303_c1, acct_5303 · trace `34f2f3ac94e5e63d028e8e54b1270436`

**DV-I04** (inconclusive): Ledgerly's API request log for this account shows no measurable slowdown this week: p95 latency is 410 ms against 400 ms the previous week, and p50 is 180 ms. The slowness the merchant sees on the dashboard is therefore not visible in API latency and needs investigation on the merchant's side or in the dashboard's front-end load path.  
Evidence: req_5404_a, acct_5404 · trace `805dfc7e857b3938e45a13c170ad8f60`

**DV-I05** (found): Ledgerly issued the $240 refund for INV-20990 on 2026-11-20 and it succeeded, so the refund was processed on our side. The merchant's report that the money never arrived should be checked against the refund's transfer to the card ending 4242, which the payment records do not show.  
Evidence: py_5505_01, py_5505_02 · trace `385bf49651c322297a6c91a4ed1218c4`

**DV-I06** (inconclusive): The records checked show no Ledgerly-side fault: all 3,100 API requests returned 200, all 90 invoice.paid webhook deliveries returned 200, and the one recent charge (py_5606_01, $480.00) succeeded against invoice INV-21010, which is paid. The vague "something is off" complaint is not explained by these records.  
Evidence: py_5606_01, INV-21010, acct_5606 · trace `75d1852f88dc5967712ffb2845932ff7`

**DV-I07** (found): All 31 invoice.finalized webhook deliveries to the merchant's endpoint (https://kestrel.example/wh) failed at the TLS handshake because the server's certificate expired on 2026-12-04. Ledgerly never got an HTTP response, so the fault is the merchant's endpoint certificate, not Ledgerly's sending.  
Evidence: acct_5707, evt_5707_f1, TS-001§1 · trace `65d04a12c80ec22ac7bdf94354ff2582`

**DV-I08** (found): The Nov 15 downgrade request was scheduled to take effect on 2026-12-01, the end of the November billing term, so the November invoice at the Growth price is the expected result. The Starter price applies from December, and the KB states no prorated refund is issued for the rest of a term. This is a policy outcome, not a billing error, and any money question goes to the billing team.  
Evidence: chg_5808_01, INV-21420, INV-21880, HC-006§6 · trace `14667ed194799023872f2ba36dac0960`

**DV-I09** (blocked): The $480 December payment (ACH debit) is still pending and has not settled, so it has not yet succeeded or failed. The invoice INV-21915 remains open until the ACH payment settles. ACH normally takes 3 to 5 business days, so the outcome is not yet known.  
Evidence: py_5909_12, INV-21915, HC-010§3 · trace `918f3deb7560c698e6a240ddc052938c`

**DV-I10** (found): The November invoice INV-21418 ($99.00) was not paid because its charge py_6010_02 failed on 2026-11-01 with reason card_expired, so the card on file at that time was expired. The merchant needs to add a current card under Settings → Billing → Payment method, then use Pay now on the invoice to retry it.  
Evidence: INV-21418, py_6010_02, HC-010§1 · trace `331e54baa90fe16ba312a479de0d5f14`

**DV-I11** (inconclusive): Code checks rejected the wait (tool-call markup in the report text). Proposed: The invoice.paid webhook for INV-21990 has not been lost: event evt_6111_p1 is still pending after 2 attempts, each timing out after 10 seconds. Ledgerly retries it automatically (up to 5 attempts over about 8 hours), so the outcome depends on whether the merchant endpoint responds within 10 seconds on the next retry.  
Evidence: none · trace `b3488e05d7fb6c0392bc89f311fcdf10`

