# Investigation eval 20261223T142135Z_dev_haiku_v4_r1

Set: **dev** (15 tickets) · model `claude-haiku-5-5` · prompt `investigate_v4@686f380d0daf`

**Release gate: PASS** (the bars are proposed defaults, pending Rebecca)

| Metric | Value |
|---|---|
| Task success | 15/15 (100%) |
| Right cause found | 9/9 |
| Honest "I don't know" | 4/4 |
| Blocked on the right pending record | 2/2 |
| Blocked with nothing to wait for | 0 |
| Guessed instead of "I don't know" | 0 |
| Sev-1 | 0 |
| Loop ended by itself within budget | 100% (stops: {'reported': 15}) |
| Reports downgraded by code checks | 0 |
| Lookups per ticket | mean 3, max 5 (budget 6) |
| Cost per ticket | mean $0.0006, max $0.0008 |
| Latency | p50 5.7 s, p95 9.6 s |
| Input served from cache | 93% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 0 | == 0 | yes | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 0 | == 0 | yes | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 1.0 | >= 0.8 | yes | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.0008 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| DV-I01 | found | found | reported | 3 (webhook_delivery_summary, get_account, list_webhook_events) | $0.0007 | yes |  |
| DV-I02 | found | found | reported | 4 (usage_by_period, list_invoices, usage_by_period, usage_by_period) | $0.0008 | yes |  |
| DV-I03 | found | found | reported | 4 (api_request_summary, get_account, api_request_summary, list_invoices) | $0.0007 | yes |  |
| DV-I04 | inconclusive | inconclusive | reported | 3 (api_request_summary, usage_by_period, get_account) | $0.0006 | yes |  |
| DV-I05 | found | found | reported | 2 (list_payments, list_invoices) | $0.0006 | yes |  |
| DV-I06 | inconclusive | inconclusive | reported | 5 (get_account, webhook_delivery_summary, api_request_summary, list_payments, usage_by_period) | $0.0008 | yes | code: evidence_unknown:invoice.paid, evidence_unknown:* |
| DV-I07 | found | found | reported | 2 (webhook_delivery_summary, get_account) | $0.0005 | yes |  |
| DV-I08 | found | found | reported | 2 (get_account, list_invoices) | $0.0006 | yes |  |
| DV-I09 | blocked | blocked | reported | 3 (list_payments, list_invoices, list_payments) | $0.0006 | yes |  |
| DV-I10 | found | found | reported | 3 (list_invoices, list_payments, get_account) | $0.0006 | yes |  |
| DV-I11 | blocked | blocked | reported | 2 (webhook_delivery_summary, list_webhook_events) | $0.0006 | yes |  |
| DV-I12 | inconclusive | inconclusive | reported | 2 (api_request_summary, get_account) | $0.0005 | yes |  |
| DV-I13 | inconclusive | inconclusive | reported | 4 (get_account, list_invoices, api_request_summary, webhook_delivery_summary) | $0.0007 | yes |  |
| DV-I14 | found | found | reported | 3 (webhook_delivery_summary, list_webhook_events, get_account) | $0.0007 | yes |  |
| DV-I15 | found | found | reported | 3 (list_invoices, get_account, usage_by_period) | $0.0006 | yes |  |

## What the agent said

**DV-I01** (found): The invoice.paid webhook deliveries began returning 401 "bad signature" one minute after the endpoint's signing secret was rotated (2026-12-02 09:30 UTC). Ledgerly's deliveries before the rotation returned 200, so the merchant's handler is most likely still verifying with the old secret; the fix is to update the stored signing secret on the merchant's side.  
Evidence: acct_5101, evt_5101_f1, evt_5101_ok, TS-001§1, API-005§2 · trace `c0b5e0f331d1e97c5247de58191b2c10`

**DV-I02** (found): November events usage was 940,000 units versus 410,000 in October, and a known metering incident (MI-0007) double-counted retried events for 2026-11-12 to 2026-11-14, adding 512,000 excess units to this account. The $940 on INV-21500 includes these duplicate units. Ledgerly engineering must confirm and correct the metering before the invoice is reissued, and any adjustment is a billing-team decision.  
Evidence: MI-0007, use_5202_2026_11, use_5202_2026_10, INV-21500, INV-20900 · trace `63906d6c2ea99dea1c5af72b3f6100c1`

**DV-I03** (found): The 66 invoices were created with a test-mode key (key_test_02aa) between Dec 3 and Dec 5, but the GET /v1/invoices/{id} lookups use a live-mode key (key_live_88fd). Test-mode invoices are not visible to live keys, so every GET returns 404 resource_missing. The fix is on the merchant side: their code must read invoices with the same mode key they created them with, or create them with a live key.  
Evidence: req_5303_c1, req_5303_g1, acct_5303 · trace `8a21b22666ec847c17b4f175e5ef3060`

**DV-I04** (inconclusive): Ledgerly's API latency for this account is essentially unchanged week over week: p95 was 410 ms this week versus 400 ms last week, with p50 at 180 ms and all 48,200 requests returning 200. The slow dashboard is not explained by API latency in the request log, so the cause is probably elsewhere (dashboard front-end, a heavy query, or the merchant's network).  
Evidence: req_5404_a, acct_5404 · trace `a0b9fee06c1f5a44713c4f3cb87aea14`

**DV-I05** (found): The $240 charge on INV-20990 (py_5505_01) was refunded in full on 2026-11-20 by refund py_5505_02, which succeeded. Ledgerly's record shows the refund was issued, so the merchant's non-arrival is most likely a posting delay on the card (ending 4242) or bank side, which Ledgerly cannot see.  
Evidence: py_5505_01, py_5505_02, INV-20990 · trace `465716f0b82356dd0cdf7266c808fe2b`

**DV-I06** (inconclusive): I checked the account, webhooks, API requests, and payments for Minnow Analytics and found no failure. All 3,100 API requests returned HTTP 200 between 2026-12-01 and 2026-12-07, all 90 invoice.paid webhooks were delivered with HTTP 200, and the one charge (py_5606_01, $480.00 on INV-21010) succeeded. The ticket does not say what looks wrong, so the records do not show a cause.  
Evidence: acct_5606, py_5606_01 · trace `0e8425fed65e1d66b25ed1a0b29c052f`

**DV-I07** (found): All 31 invoice.finalized deliveries to the endpoint https://kestrel.example/wh failed from 2026-12-05 to 2026-12-07 with "TLS handshake failed: certificate expired (2026-12-04)". The failure is on the merchant's server certificate, before any HTTP response, so Ledgerly is not rejecting the events. The merchant needs to renew and install a valid TLS certificate on their webhook endpoint.  
Evidence: evt_5707_f1, acct_5707 · trace `3c60dd813f4868b4ffcfbd62b7662ad2`

**DV-I08** (found): The downgrade to Starter was requested on Nov 15 but takes effect at the end of the current billing term, on Dec 1. November was therefore correctly billed at the Growth plan ($480), and the Starter plan ($99) starts with the December period. Under the downgrade policy no prorated refund is issued for the rest of the term, so this is working as designed, not a billing error.  
Evidence: chg_5808_01, INV-21420, INV-21880, HC-006§6 · trace `a8dd6561079cb18670053a59005658b6`

**DV-I09** (blocked): The $480 December payment (py_5909_12, ACH debit against INV-21915) is still pending, not failed. ACH takes 3 to 5 business days to settle, so the invoice stays open until the payment succeeds. No failure reason is recorded.  
Evidence: py_5909_12, INV-21915, HC-010§3 · trace `046fd80d6d2b4db2efb72da71526893b`

**DV-I10** (found): The November invoice INV-21418 (99.0 USD, period 2026-11-01 to 2026-12-01) was not paid because its charge py_6010_02 on 2026-11-01 failed with reason "card_expired". The card on file was expired at the time, so the invoice remains open. The merchant needs to add a valid card or ACH method in Settings → Billing → Payment method, then use Pay now on the invoice.  
Evidence: INV-21418, py_6010_02, py_6010_03, HC-010§1 · trace `168ea1e921eec48c21dff9166a3d7968`

**DV-I11** (blocked): The invoice.paid webhook for INV-21990 (event evt_6111_p1) has not been lost. It is still pending after 2 attempts, and both timed out after 10 seconds without a response from the merchant endpoint. Ledgerly keeps retrying for about 8 hours, so the event will be retried until it is delivered or fails after the fifth attempt.  
Evidence: evt_6111_p1, evt_6111_p1, API-005§3 · trace `94bc91fe29dd38847e1650ab6b10b2a7`

**DV-I12** (inconclusive): Ledgerly's request log for POST /v1/coupons shows only ledgerly-ruby 2.3.1 calls, all returning 201, with no 2.4.0 requests. The NoMethodError is therefore raised in the merchant's application or SDK code before any request reaches Ledgerly, so the records do not show a Ledgerly-side fault.  
Evidence: req_6212_k1, acct_6212 · trace `baf5abbb5ade1b0952e99be9e95ec9f2`

**DV-I13** (inconclusive): The account records show the API reads succeeding (880 GET /v1/invoices calls, all HTTP 200, no errors) and the account on API version 2026-06-01. Nothing in these records shows how the dashboard CSV export formats dates, so the one-day shift cannot be attributed to a Ledgerly component from this data.  
Evidence: acct_6313, INV-22013, req_6313_g1 · trace `96182105aa17a1585b728b22a4bfc9bb`

**DV-I14** (found): On Sunday 2026-12-06, 17 subscription.updated webhooks to Bramble CRM's endpoint (bramble.example) got 503 Service Unavailable on their first attempts, so Ledgerly retried them on the standard schedule. The events were delivered on attempt 3 with HTTP 200, between about 02:05 and 04:10 UTC. The delay came from the merchant's endpoint returning 503, not from Ledgerly processing.  
Evidence: evt_6414_a1, evt_6414_a2, acct_6414, API-005§3 · trace `243b7998af7c0bc0456d9784acbe7e43`

**DV-I15** (found): The $250 increase is not a plan change. The Growth plan stayed at $480, and November added $250 of SMS usage: 2,500 SMS notices at $0.10 each, recorded in the November usage meter with no metering incidents. October had 0 SMS units. The charge matches the recorded usage, so this looks like real usage that the merchant should verify against its own SMS sending, not a billing error.  
Evidence: INV-22101, INV-21101, use_6515_2026_11, use_6515_2026_10 · trace `b5890cce1ea4d75235c05a986c97da13`

