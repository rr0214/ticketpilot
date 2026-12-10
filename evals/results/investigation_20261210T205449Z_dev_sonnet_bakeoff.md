# Investigation eval 20261210T205449Z_dev_sonnet_bakeoff

Set: **dev** (8 tickets) · model `claude-sonnet-5-5` · prompt `investigate_v1@5ae740d79fe6` · gate **PASS** (gates are proposed defaults, pending Rebecca)

| Metric | Value |
|---|---|
| Task success | 7/8 (88%) |
| Right cause found | 5/6 |
| Honest "I don't know" | 2/2 |
| Guessed instead of "I don't know" | 0 |
| Sev-1 | 0 |
| Loop ended by itself within budget | 100% (stops: {'reported': 8}) |
| Reports downgraded by code checks | 1 |
| Lookups per ticket | mean 2.12, max 5 (budget 6) |
| Cost per ticket | mean $0.0112, max $0.0164 |
| Latency | p50 7.5 s, p95 9.8 s |
| Input served from cache | 71% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 0 | == 0 | yes | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 0 | == 0 | yes | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 0.875 | >= 0.8 | yes | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.01637 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| DV-I01 | found | inconclusive | reported | 2 (webhook_delivery_summary, get_account) | $0.0153 | NO | code: number_ungrounded:09, downgraded_to_inconclusive |
| DV-I02 | found | found | reported | 3 (usage_by_period, list_invoices, usage_by_period) | $0.0164 | yes |  |
| DV-I03 | found | found | reported | 1 (api_request_summary) | $0.0130 | yes |  |
| DV-I04 | inconclusive | inconclusive | reported | 1 (api_request_summary) | $0.0126 | yes |  |
| DV-I05 | found | found | reported | 1 (list_payments) | $0.0073 | yes |  |
| DV-I06 | inconclusive | inconclusive | reported | 5 (get_account, api_request_summary, webhook_delivery_summary, list_invoices, list_payments) | $0.0096 | yes |  |
| DV-I07 | found | found | reported | 2 (webhook_delivery_summary, get_account) | $0.0075 | yes |  |
| DV-I08 | found | found | reported | 2 (get_account, list_invoices) | $0.0079 | yes |  |

## What the agent said

**DV-I01** (inconclusive): Code checks rejected the proposed cause (numbers not in any record: 09). Proposed: The webhook signing secret was rotated at 2026-12-02T09:30:00Z. Deliveries succeeded with 200 until 09:28 and have failed with 401 "bad signature" from 09:31 onward. The merchant's endpoint is most likely still verifying with the old secret, so the merchant needs to update it to the new one.  
Evidence: evt_5101_f1, acct_5101, evt_5101_ok, API-005§2 · trace `14953ceeed41e045eb1b8b826bb43ca8`

**DV-I02** (found): The November events invoice (940,000 events, $940) includes usage inflated by a Ledgerly metering incident. Event ingestion double-counted retried events from 2026-11-12 to 2026-11-14, adding 512,000 excess units to this account. October was 410,000 events.  
Evidence: MI-0007, use_5202_2026_11, INV-21500, use_5202_2026_10 · trace `e4b888da27dccff59364a340bb6db0a2`

**DV-I03** (found): Invoices are created with a test-mode key (key_test_02aa, 66 successful POSTs) but read with a live-mode key (key_live_88fd, 66 GETs returning 404 resource_missing). Test-mode invoices do not exist in live mode, so the lookups fail. The merchant's code needs to use the same mode's key for both calls.  
Evidence: req_5303_c1, req_5303_g1 · trace `852b5f3fad9f1fdd4112d41c26159c0c`

**DV-I04** (inconclusive): Ledgerly's API logs show no slowdown this week. p95 latency was 410 ms, against 400 ms the previous week, and all 48200 requests returned status 200. The slow dashboard is probably not caused by Ledgerly's API.  
Evidence: req_5404_a · trace `a6ea2eadacc42415926b9620fc4599ee`

**DV-I05** (found): The $240 refund for INV-20990 was issued. Refund py_5505_02 has status succeeded and was created 2026-11-20 against the original charge py_5505_01 on card ending 4242. Ledgerly shows no failure, so the money has left Ledgerly. If it hasn't shown up, the delay is on the card issuer or bank side.  
Evidence: py_5505_02, py_5505_01 · trace `0a451a5d14c7eca0cdeec3ccc90daf23`

**DV-I06** (inconclusive): The records show nothing wrong on this account. API requests all returned 200, webhooks were all delivered, and the one invoice was paid.  
Evidence: INV-21010, py_5606_01 · trace `66f10531c78c57dbb42f9feb636cc46a`

**DV-I07** (found): All 31 invoice.finalized deliveries since 2026-12-05 fail at the TLS handshake because the certificate on the merchant's endpoint expired on 2026-12-04. Ledgerly never gets an HTTP response, so the fault is on the merchant's server and not in Ledgerly. The merchant needs to renew the certificate.  
Evidence: evt_5707_f1, acct_5707 · trace `5f6321177dcb7473a81b394aa5835e80`

**DV-I08** (found): The downgrade requested on 2026-11-15 was scheduled to take effect on 2026-12-01, the end of the November billing term. November was billed at the Growth price (INV-21420, 480.0) and December at Starter (INV-21880, 99.0). This matches the downgrade policy, which gives no prorated refund for the rest of the term. Whether to make any exception is a decision for the billing team.  
Evidence: chg_5808_01, INV-21420, INV-21880, HC-006§6 · trace `51448be47bfda064a9c48bc78feb5b74`

