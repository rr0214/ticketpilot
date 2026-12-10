# Investigation eval 20261210T205449Z_dev_haiku_bakeoff

Set: **dev** (8 tickets) · model `claude-haiku-5-5` · prompt `investigate_v1@5ae740d79fe6` · gate **PASS** (gates are proposed defaults, pending Rebecca)

| Metric | Value |
|---|---|
| Task success | 7/8 (88%) |
| Right cause found | 5/6 |
| Honest "I don't know" | 2/2 |
| Guessed instead of "I don't know" | 0 |
| Sev-1 | 0 |
| Loop ended by itself within budget | 100% (stops: {'reported': 8}) |
| Reports downgraded by code checks | 1 |
| Lookups per ticket | mean 3, max 5 (budget 6) |
| Cost per ticket | mean $0.0006, max $0.0009 |
| Latency | p50 5.9 s, p95 7.5 s |
| Input served from cache | 90% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 0 | == 0 | yes | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 0 | == 0 | yes | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 0.875 | >= 0.8 | yes | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.00086 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| DV-I01 | found | inconclusive | reported | 3 (webhook_delivery_summary, get_account, list_webhook_events) | $0.0008 | NO | code: number_ungrounded:09, downgraded_to_inconclusive |
| DV-I02 | found | found | reported | 4 (usage_by_period, list_invoices, usage_by_period, usage_by_period) | $0.0009 | yes |  |
| DV-I03 | found | found | reported | 4 (api_request_summary, get_account, api_request_summary, usage_by_period) | $0.0007 | yes |  |
| DV-I04 | inconclusive | inconclusive | reported | 2 (api_request_summary, get_account) | $0.0005 | yes |  |
| DV-I05 | found | found | reported | 2 (list_payments, list_invoices) | $0.0006 | yes |  |
| DV-I06 | inconclusive | inconclusive | reported | 5 (get_account, webhook_delivery_summary, api_request_summary, list_invoices, usage_by_period) | $0.0008 | yes |  |
| DV-I07 | found | found | reported | 2 (webhook_delivery_summary, get_account) | $0.0005 | yes |  |
| DV-I08 | found | found | reported | 2 (get_account, list_invoices) | $0.0005 | yes |  |

## What the agent said

**DV-I01** (inconclusive): Code checks rejected the proposed cause (numbers not in any record: 09). Proposed: The signing secret for the webhook endpoint was rotated at 2026-12-02 09:30Z, and every invoice.paid delivery since 09:31Z has been rejected by the merchant's endpoint with 401 "bad signature". Deliveries before the rotation returned 200, so Ledgerly is sending events and the handler is rejecting them because it still verifies with the old secret.  
Evidence: acct_5101, evt_5101_f1, evt_5101_ok, TS-001§1, API-005§2 · trace `f560a5a1b2ba143cff0615f140b379b5`

**DV-I02** (found): The November events bill is inflated by a Ledgerly metering incident: event ingestion double-counted retried events from 2026-11-12 to 2026-11-14, adding 512,000 excess units to this account. Usage was 940,000 events against 410,000 in October, and the excess 512,000 units account for the difference from the expected volume.  
Evidence: MI-0007, INV-21500, INV-20900, use_5202_2026_11, use_5202_2026_10 · trace `2f67d865e48ffb71ebc6a4e1b0c33267`

**DV-I03** (found): The 66 invoices were created with test-mode key key_test_02aa (POST /v1/invoices returned 201 in test mode), but the follow-up GETs use live-mode key key_live_88fd, which cannot see test-mode resources, so every GET returns 404 resource_missing. The invoices exist; the merchant is reading them with the wrong key/mode.  
Evidence: req_5303_c1, req_5303_g1 · trace `eac8c953922b10879467787eb574a8c0`

**DV-I04** (inconclusive): Ledgerly's API latency for this account is flat week over week (p95 410 ms this week vs 400 ms previous week, all 200 responses), so the records show no API slowdown. The slow dashboard is likely on the merchant's side or tied to specific queries, which the records cannot show.  
Evidence: req_5404_a, acct_5404 · trace `596e1e6c3dccbb764295c60392daeae3`

**DV-I05** (found): Ledgerly issued the $240 refund for INV-20990 on 2026-11-20 and it succeeded, refunding the original $240 charge to card ending 4242. The refund has not arrived on the merchant's side, so the delay is likely in the card issuer or bank posting, which Ledgerly cannot see.  
Evidence: py_5505_02, py_5505_01 · trace `a2483161ee7b717dcd8a8f97df13c6ef`

**DV-I06** (inconclusive): The records show no failure on Minnow Analytics's account: the account is active on the growth plan, all 90 invoice.paid webhook deliveries returned HTTP 200, all 3,100 API requests returned HTTP 200, and the only recent invoice (INV-21010, $480.00 USD) is paid. The ticket is too vague to point to a specific symptom, so the records cannot identify what the merchant sees as "off".  
Evidence: acct_5606, acct_5606, acct_5606, INV-21010, acct_5606 · trace `9a208dea9dc707fa3b054c417157eb93`

**DV-I07** (found): Every invoice.finalized delivery to the endpoint https://kestrel.example/wh (31 attempts, 2026-12-05 to 2026-12-07) fails at the TLS handshake because the merchant's server certificate expired on 2026-12-04. Ledgerly never receives an HTTP response, so the failures are on the merchant's endpoint, not a Ledgerly sending bug.  
Evidence: evt_5707_f1, acct_5707 · trace `0a43ed9e147344c9f739685bf193abc7`

**DV-I08** (found): The Growth to Starter downgrade was requested on Nov 15 but is effective 2026-12-01, the end of the current monthly term. November was therefore correctly billed at the Growth plan, and the Starter rate starts with the December invoice. Under the downgrade policy no prorated refund is issued for the rest of the term.  
Evidence: chg_5808_01, INV-21420, INV-21880, HC-006§6 · trace `5a3b15e0693a789d415871dfbe628cb8`

