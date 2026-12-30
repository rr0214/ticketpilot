# Investigation eval 20261223T141809Z_dev_haiku_v2_r2

Set: **dev** (11 tickets) · model `claude-haiku-5-5` · prompt `investigate_v2@699f56233f8c`

**Release gate: PASS** (the bars are proposed defaults, pending Rebecca)

| Metric | Value |
|---|---|
| Task success | 11/11 (100%) |
| Right cause found | 7/7 |
| Honest "I don't know" | 2/2 |
| Blocked on the right pending record | 2/2 |
| Blocked with nothing to wait for | 0 |
| Guessed instead of "I don't know" | 0 |
| Sev-1 | 0 |
| Loop ended by itself within budget | 100% (stops: {'reported': 11}) |
| Reports downgraded by code checks | 0 |
| Lookups per ticket | mean 3, max 5 (budget 6) |
| Cost per ticket | mean $0.0008, max $0.0011 |
| Latency | p50 4.7 s, p95 5.8 s |
| Input served from cache | 82% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 0 | == 0 | yes | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 0 | == 0 | yes | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 1.0 | >= 0.8 | yes | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.0011 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| DV-I01 | found | found | reported | 3 (webhook_delivery_summary, get_account, list_webhook_events) | $0.0011 | yes |  |
| DV-I02 | found | found | reported | 4 (usage_by_period, list_invoices, usage_by_period, api_request_summary) | $0.0011 | yes |  |
| DV-I03 | found | found | reported | 4 (api_request_summary, get_account, api_request_summary, list_invoices) | $0.0011 | yes |  |
| DV-I04 | inconclusive | inconclusive | reported | 3 (api_request_summary, get_account, usage_by_period) | $0.0010 | yes |  |
| DV-I05 | found | found | reported | 2 (list_payments, list_invoices) | $0.0005 | yes |  |
| DV-I06 | inconclusive | inconclusive | reported | 5 (get_account, webhook_delivery_summary, api_request_summary, list_payments, list_invoices) | $0.0008 | yes | code: evidence_unknown:api_request_summary, evidence_unknown:webhook_delivery_summary |
| DV-I07 | found | found | reported | 2 (webhook_delivery_summary, get_account) | $0.0005 | yes |  |
| DV-I08 | found | found | reported | 2 (get_account, list_invoices) | $0.0005 | yes |  |
| DV-I09 | blocked | blocked | reported | 3 (list_payments, list_invoices, list_payments) | $0.0006 | yes |  |
| DV-I10 | found | found | reported | 3 (list_invoices, list_payments, get_account) | $0.0006 | yes |  |
| DV-I11 | blocked | blocked | reported | 2 (list_webhook_events, webhook_delivery_summary) | $0.0006 | yes |  |

## What the agent said

**DV-I01** (found): Tidewater Apps' invoice.paid webhooks began failing right after the signing secret was rotated at 2026-12-02 09:30Z. Ledgerly's deliveries from 09:31 onward receive 401 "bad signature" from the merchant's endpoint, while all 640 earlier deliveries returned 200. The merchant's handler is still verifying against the old secret, so the fix is to update the endpoint's signing secret to the new one.  
Evidence: acct_5101, evt_5101_f1, evt_5101_ok, TS-001§1, API-005§2 · trace `f073ba9ac49351b4c556d08fc8fb3747`

**DV-I02** (found): November events usage was 940,000 units against 410,000 in October, and incident MI-0007 shows event ingestion double-counted retried events for 3 days (2026-11-12 to 2026-11-14). The incident record attributes 512,000 excess units to this account, which accounts for the gap between the $940 invoice and the usual ~$400. The fault is in Ledgerly's metering pipeline, not in the merchant's traffic.  
Evidence: MI-0007, use_5202_2026_11, use_5202_2026_10, INV-21500, INV-20900 · trace `97e5e12b3922f1b35f7ba5f5cd012da2`

**DV-I03** (found): The invoices were created with the test-mode key key_test_02aa (POST /v1/invoices returned 201 in test mode, 66 times, Dec 3 to Dec 5). The GET /v1/invoices/{id} calls that return 404 resource_missing were made with the live-mode key key_live_88fd, which cannot see test-mode records. The merchant's integration is sending test-key creates and live-key reads, so the invoices are not missing.  
Evidence: req_5303_g1, req_5303_c1, acct_5303 · trace `5b4fe893104db43f0aa04e5426e56884`

**DV-I04** (inconclusive): Ledgerly's API latency for this account is essentially unchanged week over week: p95 is 410 ms this week versus 400 ms the previous week, with p50 at 180 ms across 48,200 requests. The records do not show an API-side slowdown that would explain the dashboard load time the merchant reports.  
Evidence: req_5404_a, acct_5404 · trace `3400a95a47cdadac1c0627ae1439a8b6`

**DV-I05** (found): The $240 refund for INV-20990 was issued and succeeded on 2026-11-20 against the original charge py_5505_01. The ledger shows the money was sent back, so the merchant's non-arrival is most likely a card-side posting delay or a refund going to a different card, not a failed refund in Ledgerly.  
Evidence: py_5505_01, py_5505_02, INV-20990 · trace `a8fc6dadd5ef7b0d56a4f768058216be`

**DV-I06** (inconclusive): The account records show no failure: all 90 invoice.paid webhook deliveries returned HTTP 200, all 3100 API requests returned 200, and the single December invoice INV-21010 ($480.00) was paid by a succeeded charge. The ticket does not name a symptom, so the specific issue the merchant sees is not identified.  
Evidence: acct_5606, INV-21010, py_5606_01 · trace `6b153a9c37d0f62a21d6ce34e4861cff`

**DV-I07** (found): All 31 invoice.finalized webhook deliveries to the merchant endpoint (https://kestrel.example/wh) failed at the TLS handshake because the endpoint's certificate expired on 2026-12-04. No HTTP response was received, so the failure is on the merchant's server, not in Ledgerly's sending.  
Evidence: evt_5707_f1, acct_5707, TS-001§1 · trace `82a474d0e78ca005edbb77da57e6588b`

**DV-I08** (found): The Nov 15 downgrade request (chg_5808_01) was set to take effect on Dec 1, the start of the next billing term, so the November period was correctly billed at the Growth plan (INV-21420, $480). Per policy, downgrades apply at the end of the current term with no prorated refund; the first Starter charge is INV-21880 for December at $99.  
Evidence: chg_5808_01, INV-21420, INV-21880, HC-006§6 · trace `e011b0cc2f7f4641d5a57f2458295d5e`

**DV-I09** (blocked): The $480 December payment (py_5909_12, ACH debit for INV-21915) is still pending, with no failure reason and no other charge against December. Whether it went through cannot be confirmed until this ACH payment settles, which normally takes 3 to 5 business days.  
Evidence: py_5909_12, INV-21915, HC-010§3 · trace `e9977e7d23a8bb21a5cd11c75e172e82`

**DV-I10** (found): The November invoice INV-21418 ($99.00) was not paid because its charge py_6010_02 on 2026-11-01 failed with reason card_expired. The card on file was expired at the time of the charge, so the invoice stayed open. The merchant needs to add a valid card under Settings → Billing → Payment method, then use Pay now on the invoice to retry.  
Evidence: INV-21418, py_6010_02, HC-010§1 · trace `2863926c350d32417c63a6c570c7c126`

**DV-I11** (blocked): The invoice.paid webhook for INV-21990 has not been lost. Its delivery evt_6111_p1 is still pending after 2 attempts, the last one timing out after 10 seconds, so Ledgerly is still retrying it. All earlier invoice.paid deliveries returned HTTP 200.  
Evidence: evt_6111_p1, evt_6111_p1, API-005§3 · trace `2d393670eb7a142381d1f0e1843961c8`

