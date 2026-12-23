# Investigation eval 20261223T142135Z_dev_haiku_v4_r2

Set: **dev** (15 tickets) · model `claude-haiku-5-5` · prompt `investigate_v4@686f380d0daf`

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
| Lookups per ticket | mean 3.13, max 6 (budget 6) |
| Cost per ticket | mean $0.0008, max $0.0011 |
| Latency | p50 6.2 s, p95 9.4 s |
| Input served from cache | 84% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 0 | == 0 | yes | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 0 | == 0 | yes | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 0.933 | >= 0.8 | yes | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.00113 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| DV-I01 | found | found | reported | 2 (webhook_delivery_summary, get_account) | $0.0010 | yes |  |
| DV-I02 | found | found | reported | 4 (usage_by_period, list_invoices, usage_by_period, api_request_summary) | $0.0011 | yes |  |
| DV-I03 | found | found | reported | 4 (api_request_summary, get_account, api_request_summary, usage_by_period) | $0.0007 | yes |  |
| DV-I04 | inconclusive | inconclusive | reported | 3 (api_request_summary, get_account, usage_by_period) | $0.0010 | yes |  |
| DV-I05 | found | found | reported | 2 (list_payments, list_invoices) | $0.0009 | yes |  |
| DV-I06 | inconclusive | inconclusive | reported | 6 (get_account, webhook_delivery_summary, list_invoices, list_payments, api_request_summary, usage_by_period) | $0.0008 | yes | code: evidence_unknown:invoice.paid |
| DV-I07 | found | found | reported | 2 (webhook_delivery_summary, get_account) | $0.0006 | yes |  |
| DV-I08 | found | found | reported | 2 (get_account, list_invoices) | $0.0005 | yes |  |
| DV-I09 | blocked | blocked | reported | 3 (list_payments, list_invoices, list_payments) | $0.0006 | yes |  |
| DV-I10 | found | found | reported | 3 (list_invoices, list_payments, get_account) | $0.0006 | yes |  |
| DV-I11 | blocked | blocked | reported | 2 (list_webhook_events, webhook_delivery_summary) | $0.0006 | yes |  |
| DV-I12 | inconclusive | inconclusive | reported | 3 (api_request_summary, get_account, api_request_summary) | $0.0007 | yes |  |
| DV-I13 | inconclusive | inconclusive | reported | 4 (get_account, api_request_summary, list_invoices, webhook_delivery_summary) | $0.0007 | yes |  |
| DV-I14 | found | found | reported | 3 (webhook_delivery_summary, list_webhook_events, get_account) | $0.0008 | yes | code: evidence_unknown:webhook_delivery_summary |
| DV-I15 | found | inconclusive | reported | 4 (list_invoices, get_account, usage_by_period, usage_by_period) | $0.0008 | NO | no key evidence id cited; code: malformed_report, downgraded_to_inconclusive |

## What the agent said

**DV-I01** (found): Ledgerly's invoice.paid deliveries succeeded (200) until the signing secret was rotated at 2026-12-02 09:30 UTC. Every delivery since then has been rejected by the merchant's endpoint with 401 "bad signature", so the endpoint is still verifying with the old secret. The merchant needs to update their handler to the new signing secret; Ledgerly's delivery side is working.  
Evidence: acct_5101, evt_5101_f1, evt_5101_ok, TS-001§1, API-005§2 · trace `0f4bbca23bdf281dbe32a86f388bc9ac`

**DV-I02** (found): Ledgerly's event metering double-counted retried events from 2026-11-12 to 2026-11-14, adding 512,000 excess units to this account. November usage was 940,000 units against 410,000 in October, and the 940,000 units are billed on open invoice INV-21500 at $0.001 each. The double-counting is a Ledgerly ingestion fault, so the billing team should review the charge; this finding makes no recommendation on any credit.  
Evidence: MI-0007, use_5202_2026_11, use_5202_2026_10, INV-21500, INV-20900, HC-012§1 · trace `3cdc1fd1893c1dedab18e2105f818d32`

**DV-I03** (found): The invoices are created with a test-mode key (key_test_02aa, sk_test_) and then fetched with a live-mode key (key_live_88fd, sk_live_). Test-mode records do not exist in live mode, so every GET returns 404 resource_missing. The fix belongs in the merchant's code: use the same mode's key for create and read, or read invoices with the test key while in test mode.  
Evidence: req_5303_g1, req_5303_c1 · trace `9cc579bc4a1aa8efb128dc4660c3002c`

**DV-I04** (inconclusive): Ledgerly's API request log for acct_5404 shows no measurable slowdown this week: p95 latency is 410 ms against 400 ms the previous week, and p50 is 180 ms. The slowness the merchant sees in their dashboard is therefore not explained by Ledgerly API latency on this account.  
Evidence: req_5404_a, acct_5404 · trace `2c54d1494f890d052c46b0e1ada094a8`

**DV-I05** (found): INV-20990's $240 charge was refunded in full: refund py_5505_02 succeeded on 2026-11-20 against charge py_5505_01 on the card ending 4242. The ledger shows the refund completed, so the merchant's delay is likely with their bank or card statement posting, not with Ledgerly's refund.  
Evidence: py_5505_01, py_5505_02, INV-20990 · trace `c7e1e7be0cef53884c28422485decf73`

**DV-I06** (inconclusive): The records checked show no fault: all 90 invoice.paid webhook deliveries returned HTTP 200, the single recent invoice INV-21010 (480.0 USD) was paid by a succeeded charge, and all 3100 API requests returned 200. The ticket does not name a specific symptom, so the actual problem is not identified.  
Evidence: INV-21010, py_5606_01, acct_5606 · trace `0d98adfb4c15ea39ce8848366cde7b07`

**DV-I07** (found): All 31 invoice.finalized webhook deliveries to https://kestrel.example/wh failed at the TLS handshake because the merchant endpoint's certificate expired on 2026-12-04. Ledgerly never received an HTTP response, so the fault is on the merchant's server, not in Ledgerly's sending. The merchant needs to renew the certificate on their endpoint.  
Evidence: acct_5707, evt_5707_f1, acct_5707 · trace `92d424e200d537e0c1d5bf0a89de09b4`

**DV-I08** (found): The downgrade to Starter was requested on Nov 15 but is effective Dec 1, so the November period correctly billed at the Growth price. Under the downgrade policy, the change applies at the end of the current billing term and no prorated refund is issued for the rest of the term. The Starter charge starts with the December invoice.  
Evidence: chg_5808_01, INV-21420, INV-21880, HC-006§6 · trace `9075267da28198167443c3351dfa6b45`

**DV-I09** (blocked): The $480 December payment was sent by ACH debit and is still pending, so it has not settled yet. ACH normally takes 3 to 5 business days, and the invoice stays open until the payment succeeds. Nothing is wrong with the payment, and no failure has been recorded.  
Evidence: py_5909_12, INV-21915, HC-010§3 · trace `0f9fcb28b2b2e80a908421542ac8c060`

**DV-I10** (found): The November invoice INV-21418 was not paid because its charge py_6010_02 failed on 2026-11-01 with reason card_expired. The invoice is still open because no successful retry has been recorded. The merchant should update their payment method in Settings → Billing → Payment method, then use Pay now on the invoice.  
Evidence: INV-21418, py_6010_02, HC-010§1 · trace `bd9b3c93ec3d67d1f79f6e19e7bbf133`

**DV-I11** (blocked): The invoice.paid webhook for INV-21990 (event evt_6111_p1) is not lost. It is still pending after 2 attempts, and both timed out at 10 seconds, so the merchant's endpoint is responding too slowly. Ledgerly will keep retrying on its schedule until the event is delivered or fails after 5 attempts.  
Evidence: evt_6111_p1, evt_6111_p1, API-005§3 · trace `98ec40ada7cc02a0e07a5797e209f76b`

**DV-I12** (inconclusive): Ledgerly's logs show no POST /v1/coupons requests from ledgerly-ruby 2.4.0. All 14 coupon creates were made with 2.3.1 and succeeded (201). The NoMethodError is raised inside the merchant's Ruby process, before any request reaches Ledgerly, so the cause cannot be confirmed from Ledgerly's records.  
Evidence: req_6212_k1, req_6212_c1 · trace `e532a6ddeb05c0c57bd6da738dcb4e0c`

**DV-I13** (inconclusive): The stored invoice data is correct: INV-22013 has period 2026-11-01..2026-12-01, and the API returned successful responses (880 GET /v1/invoices calls, status 200). The one-day shift therefore appears to be introduced in the dashboard CSV export step, which the records do not expose.  
Evidence: INV-22013, req_6313_g1 · trace `63114e0a9295fc56c588ea4dc26998e3`

**DV-I14** (found): The late subscription.updated webhooks on Sunday 2026-12-06 were retries. Ledgerly's first two delivery attempts for 17 events were refused with "503 Service Unavailable" by the merchant's endpoint (bramble.example), and the third attempt succeeded between about 02:05 and 04:10 UTC. Ledgerly is designed to retry in this way, so the delay came from the endpoint's failures rather than a Ledgerly processing slowdown.  
Evidence: evt_6414_a1, evt_6414_a2, API-005§3 · trace `7f8aea7cb811fb1b4a41c7b2591cd234`

**DV-I15** (inconclusive): Code checks rejected the proposed cause (no evidence id survived the check; tool-call markup in the report text). Proposed: The $250 increase is a usage charge, not a plan change: November invoice INV-22101 adds 2,500 SMS notices at $0.10 on top of the unchanged $480 Growth plan. October's invoice INV-21101 had only the plan charge, and the account's usage record shows zero SMS notices in October and 2,500 in November, with no metering incidents recorded.  
Evidence: none · trace `63bd71f369608b0a3f519b60e38b6d7b`

