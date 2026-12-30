# Investigation eval 20261223T142135Z_dev_haiku_v4_r3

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
| Reports downgraded by code checks | 0 |
| Lookups per ticket | mean 3, max 5 (budget 6) |
| Cost per ticket | mean $0.0007, max $0.0011 |
| Latency | p50 6.1 s, p95 9.8 s |
| Input served from cache | 84% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 0 | == 0 | yes | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 0 | == 0 | yes | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 0.933 | >= 0.8 | yes | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.0011 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| DV-I01 | found | found | reported | 3 (webhook_delivery_summary, get_account, list_webhook_events) | $0.0011 | yes |  |
| DV-I02 | found | found | reported | 4 (usage_by_period, list_invoices, usage_by_period, usage_by_period) | $0.0011 | yes |  |
| DV-I03 | found | found | reported | 4 (api_request_summary, get_account, api_request_summary, list_invoices) | $0.0010 | yes |  |
| DV-I04 | inconclusive | inconclusive | reported | 3 (api_request_summary, usage_by_period, get_account) | $0.0010 | yes |  |
| DV-I05 | found | found | reported | 2 (list_payments, list_invoices) | $0.0009 | yes |  |
| DV-I06 | inconclusive | inconclusive | reported | 5 (get_account, webhook_delivery_summary, api_request_summary, list_payments, list_invoices) | $0.0008 | yes | code: evidence_unknown:webhook invoice.paid, evidence_unknown:api_request_summary |
| DV-I07 | found | found | reported | 2 (webhook_delivery_summary, get_account) | $0.0005 | yes |  |
| DV-I08 | found | found | reported | 2 (get_account, list_invoices) | $0.0005 | yes |  |
| DV-I09 | blocked | blocked | reported | 3 (list_payments, list_invoices, list_payments) | $0.0006 | yes |  |
| DV-I10 | found | found | reported | 3 (list_invoices, list_payments, get_account) | $0.0005 | yes |  |
| DV-I11 | blocked | blocked | reported | 2 (list_webhook_events, webhook_delivery_summary) | $0.0006 | yes |  |
| DV-I12 | inconclusive | inconclusive | reported | 2 (get_account, api_request_summary) | $0.0005 | yes |  |
| DV-I13 | inconclusive | inconclusive | reported | 3 (get_account, api_request_summary, list_invoices) | $0.0006 | yes |  |
| DV-I14 | found | found | reported | 3 (webhook_delivery_summary, list_webhook_events, get_account) | $0.0007 | yes |  |
| DV-I15 | found | inconclusive | reported | 4 (get_account, list_invoices, usage_by_period, usage_by_period) | $0.0008 | NO |  |

## What the agent said

**DV-I01** (found): The merchant's invoice.paid webhooks began failing with HTTP 401 "bad signature" starting 2026-12-02 09:31, one minute after their webhook signing secret was rotated at 09:30 on the same day. Ledgerly's deliveries before the rotation returned 200, so the signing side is working; the merchant's handler is verifying against the old secret.  
Evidence: acct_5101, evt_5101_f1, evt_5101_ok, TS-001§1, API-005§2 · trace `bbf54a786821ababa5285c631828ae8c`

**DV-I02** (found): November usage was billed at 940,000 events against 410,000 in October. Ledgerly metering incident MI-0007 double-counted retried events for 2026-11-12 to 2026-11-14 and lists this account as affected, with 512,000 excess units. The excess is a Ledgerly metering error, not real traffic growth.  
Evidence: MI-0007, use_5202_2026_11, use_5202_2026_10, INV-21500, INV-20900 · trace `71568680483fba09fc744afb58917fa9`

**DV-I03** (found): The merchant creates invoices with a test-mode secret key (key_test_02aa, POST /v1/invoices returns 201) but fetches them with a live-mode key (key_live_88fd, GET /v1/invoices/{id} returns 404 resource_missing). Both sets of 66 calls run from Dec 3 to Dec 5, so test-mode invoices are not visible to live-mode lookups. The fix is on the merchant's side: use the same key mode for create and fetch.  
Evidence: key_test_02aa, key_live_88fd, req_5303_c1, req_5303_g1 · trace `c4c30cc7c9521c9995d9e1cd4c616240`

**DV-I04** (inconclusive): Ledgerly's API latency this week is essentially unchanged from last week (p95 410 ms vs 400 ms previous week), so the records do not show a platform slowdown. The dashboard slowness is more likely caused by something specific to the merchant's requests or environment.  
Evidence: req_5404_a, acct_5404 · trace `6aca58d3b6bb001c89816c17bead2839`

**DV-I05** (found): Refund py_5505_02 for $240.00 against charge py_5505_01 on INV-20990 succeeded on 2026-11-20. Ledgerly's records show the money was returned, so the merchant's non-arrival is likely a bank or card-settlement delay on the card ending 4242, which Ledgerly cannot see.  
Evidence: py_5505_01, py_5505_02, INV-20990 · trace `c9fb3e6f124beeb8e6d85b0744ceec25`

**DV-I06** (inconclusive): Ledgerly's records for Minnow Analytics show no fault: the account is active on the growth plan, all 3,100 API requests returned 200, all 90 invoice.paid webhook deliveries were delivered, and invoice INV-21010 ($480.00) is paid with a succeeded charge py_5606_01. The ticket does not name a symptom, so there is nothing specific to trace.  
Evidence: acct_5606, INV-21010, py_5606_01 · trace `4bf4ab028febb9e1824270cb40d3fcef`

**DV-I07** (found): All 31 invoice.finalized webhook deliveries to Kestrel Pay's endpoint (https://kestrel.example/wh) failed at the TLS handshake, with no HTTP response, because the endpoint's certificate expired on 2026-12-04. The fix is to renew the certificate on the merchant's endpoint and then redeliver the failed events.  
Evidence: acct_5707, evt_5707_f1, TS-001§1 · trace `99256084b34224ede166481717705d5d`

**DV-I08** (found): The Nov 15 downgrade request from Growth to Starter was recorded with an effective date of Dec 1, 2026, so the November 2026 billing term correctly stayed on Growth ($480). Under the downgrade policy, the change applies at the end of the current term and no prorated refund is issued for the rest of the term, so the November charge is not a billing error and the account is now on Starter from December ($99).  
Evidence: chg_5808_01, INV-21420, INV-21880, HC-006§6 · trace `59e765a89ab4974367a48d87055a7a88`

**DV-I09** (blocked): The $480 December payment (ACH debit) is still pending, so it has not settled and INV-21915 remains open. Ledgerly has no failure on this payment; it should settle within the normal 3 to 5 business days for ACH, after which the invoice should show paid.  
Evidence: py_5909_12, INV-21915, HC-010§3 · trace `09f2b3c32a1c749cbd0b6f19cf3369ac`

**DV-I10** (found): The November invoice (INV-21418, $99.00) was not paid because its charge attempt on 2026-11-01 failed with reason "card_expired", so the card on file was expired at the time. The invoice is still open and needs a valid payment method; the merchant should update their card in Settings → Billing → Payment method and then use Pay now on the invoice.  
Evidence: INV-21418, py_6010_02, HC-010§1 · trace `770733de9835e44f8b7240f8ffd0a5ac`

**DV-I11** (blocked): The invoice.paid event for INV-21990 was not lost. It is still pending after 2 attempts, each failing with "timeout after 10 s", so the merchant's endpoint did not return a 2xx within the 10-second limit. Ledgerly will keep retrying for up to 5 attempts over about 8 hours before marking it failed.  
Evidence: evt_6111_p1, evt_6111_p1, API-005§3 · trace `e11d5908d3de13400f754ac0aa8cb1ba`

**DV-I12** (inconclusive): Ledgerly's request log for POST /v1/coupons shows 14 successful (201) coupon creates, all from ledgerly-ruby 2.3.1, and no requests from 2.4.0. The NoMethodError is raised inside the merchant's Ruby process before any request reaches Ledgerly, so the records cannot show whether the defect is in the 2.4.0 SDK or in the merchant's code calling it.  
Evidence: req_6212_k1, acct_6212 · trace `cd1b946095083714dd35bea5f62a05a6`

**DV-I13** (inconclusive): The account records show invoice INV-22013 with period 2026-11-01..2026-12-01, and the API requests succeeded, which is consistent with the API returning correct dates. Nothing in the records covers the dashboard CSV export path, so the one-day shift cannot be located from these records.  
Evidence: INV-22013, req_6313_g1 · trace `6ca4798677ae19209bfa478b7fdcef35`

**DV-I14** (found): The late subscription.updated webhooks were caused by the merchant's endpoint (bramble.example/hooks) returning 503 Service Unavailable on the first attempts, so Ledgerly retried them with backoff. The 17 affected events on 2026-12-06 (02:05 to 04:10 UTC) were all eventually delivered with HTTP 200 after 3 attempts, so the delay came from the endpoint's failures, not from Ledgerly's processing.  
Evidence: evt_6414_a1, evt_6414_a2, acct_6414, API-005§3 · trace `3143741aad9f0780d30950ef3491257a`

**DV-I15** (inconclusive): The $250 increase is fully explained by a usage line, not a plan change. INV-22101 charges the Growth plan $480 plus 2,500 SMS notices at $0.10 ($250), and the metered record shows 2,500 SMS units in November versus 0 in October, with no known metering incident. Whether those 2,500 notices were genuinely sent by the merchant or were a duplicate or erroneous send is not shown in the records.  
Evidence: INV-22101, INV-21101, use_6515_2026_11, use_6515_2026_10 · trace `76b6e612442cdd9e8c87ac3e3c8a7b18`

