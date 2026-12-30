# Investigation eval 20261223T141809Z_dev_haiku_v2_r3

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
| Lookups per ticket | mean 3.09, max 5 (budget 6) |
| Cost per ticket | mean $0.0008, max $0.0012 |
| Latency | p50 4.7 s, p95 6.4 s |
| Input served from cache | 84% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 0 | == 0 | yes | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 0 | == 0 | yes | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 1.0 | >= 0.8 | yes | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.00123 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| DV-I01 | found | found | reported | 3 (webhook_delivery_summary, get_account, list_webhook_events) | $0.0011 | yes | code: evidence_unknown:webhook_delivery_summary |
| DV-I02 | found | found | reported | 5 (usage_by_period, list_invoices, usage_by_period, api_request_summary, usage_by_period) | $0.0012 | yes |  |
| DV-I03 | found | found | reported | 3 (api_request_summary, api_request_summary, get_account) | $0.0010 | yes |  |
| DV-I04 | inconclusive | inconclusive | reported | 4 (api_request_summary, usage_by_period, webhook_delivery_summary, get_account) | $0.0011 | yes |  |
| DV-I05 | found | found | reported | 2 (list_payments, list_invoices) | $0.0006 | yes |  |
| DV-I06 | inconclusive | inconclusive | reported | 5 (get_account, webhook_delivery_summary, api_request_summary, list_payments, list_invoices) | $0.0008 | yes |  |
| DV-I07 | found | found | reported | 2 (webhook_delivery_summary, get_account) | $0.0005 | yes |  |
| DV-I08 | found | found | reported | 2 (get_account, list_invoices) | $0.0005 | yes |  |
| DV-I09 | blocked | blocked | reported | 3 (list_payments, list_invoices, list_payments) | $0.0005 | yes |  |
| DV-I10 | found | found | reported | 3 (list_invoices, list_payments, get_account) | $0.0006 | yes |  |
| DV-I11 | blocked | blocked | reported | 2 (list_webhook_events, webhook_delivery_summary) | $0.0005 | yes |  |

## What the agent said

**DV-I01** (found): The merchant's signing secret was rotated on 2026-12-02 at 09:30 UTC, and every invoice.paid delivery since 09:31 has been rejected by the merchant's endpoint with 401 "bad signature". Ledgerly is sending the events; the merchant's handler is rejecting the signature, so the merchant needs to update their endpoint to the new signing secret (the old secret stays valid for 24 hours per policy).  
Evidence: acct_5101, evt_5101_f1, TS-001§1, API-005§2 · trace `902281d47884e29354a0eea91e574db9`

**DV-I02** (found): The November usage overbilling comes from a Ledgerly metering bug: event ingestion double-counted retried events from 2026-11-12 to 2026-11-14, adding 512,000 excess units to this account. Invoice INV-21500 bills 940,000 events, while October (INV-20900) billed 410,000, so the excess matches the incident and the billing error is on Ledgerly's side.  
Evidence: MI-0007, INV-21500, INV-20900, use_5202_2026_11 · trace `a6d3eea0e9da06c246f9cffbd38652fe`

**DV-I03** (found): The merchant creates invoices with a test-mode key (key_test_02aa), which succeed with 201, but reads them back with a live-mode key (key_live_88fd), which returns 404 resource_missing. Test-mode invoices do not exist in live mode, so the GETs fail. The merchant's own code is using the wrong key for each environment.  
Evidence: req_5303_g1, req_5303_c1, API-001§1 · trace `ed1155fbfba7c9f3c42b131de8bfc498`

**DV-I04** (inconclusive): Ledgerly's API request log for this account shows no meaningful slowdown this week: p95 latency is 410 ms against 400 ms the previous week, and p50 is 180 ms across 48,200 requests, all returning 200. The slow dashboard load is therefore not visible in the API layer, and the cause is still open.  
Evidence: req_5404_a, acct_5404 · trace `46134b4f6de40126fe032a20b48da182`

**DV-I05** (found): Ledgerly's records show the $240 charge on INV-20990 was refunded in full: refund py_5505_02 succeeded on 2026-11-20 against charge py_5505_01, with no failure reason. The refund was issued on Ledgerly's side, so the customer's "never arrived" complaint is about settlement to the card (card ending 4242) after that point, which Ledgerly's records cannot show.  
Evidence: py_5505_01, py_5505_02, INV-20990 · trace `9858f60e0dd5b4e9a034b45c729dba72`

**DV-I06** (inconclusive): The account records show no failure: invoice INV-21010 for $480.00 is paid, payment py_5606_01 succeeded, all 90 invoice.paid webhook deliveries returned HTTP 200, and all 3,100 API requests returned 200. The ticket does not say what looks wrong, so the records do not show the problem the merchant sees.  
Evidence: INV-21010, py_5606_01, acct_5606 · trace `5eab6a41bd324b44e0b42240581b1a03`

**DV-I07** (found): All 31 invoice.finalized webhook deliveries to the Kestrel Pay endpoint (https://kestrel.example/wh) failed at the TLS handshake because the endpoint's certificate expired on 2026-12-04. Ledgerly never received an HTTP response from the handler, so the failures are on the merchant's server certificate, not on Ledgerly's sending side.  
Evidence: evt_5707_f1, acct_5707, TS-001§1 · trace `0095bb7d290ca93ec6b556587fc357d8`

**DV-I08** (found): The downgrade was requested on Nov 15 but is effective Dec 1, so the November term correctly billed at the Growth plan. Ledgerly policy applies downgrades at the end of the current billing term with no prorated refund, so the November Growth charge is the expected result, not a billing error. The December invoice is already at Starter.  
Evidence: chg_5808_01, INV-21420, INV-21880, HC-006§6 · trace `906969db317ea95159437686ce229172`

**DV-I09** (blocked): The $480 December payment was made by ACH debit and is still pending, so it has not settled yet. ACH normally takes 3 to 5 business days to settle, and the invoice INV-21915 remains open until the payment succeeds. No failure is recorded, and there is no duplicate card charge to explain.  
Evidence: py_5909_12, INV-21915, HC-010§3 · trace `084807bc2c9fa04b3d9a683c260ca8d8`

**DV-I10** (found): The November invoice INV-21418 is still open because its charge py_6010_02 for $99.00 failed on 2026-11-01 with reason card_expired. The card on file was expired at the time of the charge, so the invoice was never paid. The merchant needs to add a valid card or ACH account, then use Pay now on the invoice to retry.  
Evidence: INV-21418, py_6010_02, HC-010§1 · trace `cdbbbcdf6319ce9bef00c2958e50cc87`

**DV-I11** (blocked): The invoice.paid event for INV-21990 (evt_6111_p1) has not been lost. It is still pending after 2 attempts, both timing out at 10 seconds, and Ledgerly keeps retrying for about 8 hours before marking it failed. Every other invoice.paid delivery returned HTTP 200.  
Evidence: evt_6111_p1, evt_6111_p1, API-005§3 · trace `6d67fd86df750f8793592395457ea7a4`

