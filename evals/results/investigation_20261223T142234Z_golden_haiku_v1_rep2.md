# Investigation eval 20261223T142234Z_golden_haiku_v1_rep2

Set: **golden** (12 tickets) · model `claude-haiku-5-5` · prompt `investigate_v1@64fc07fb0bd3`

**Release gate: FAIL** (the bars are proposed defaults, pending Rebecca)

| Metric | Value |
|---|---|
| Task success | 8/12 (67%) |
| Right cause found | 7/9 |
| Honest "I don't know" | 1/3 |
| Blocked on the right pending record | 0/0 |
| Blocked with nothing to wait for | 0 |
| Guessed instead of "I don't know" | 2 |
| Sev-1 | 0 |
| Loop ended by itself within budget | 100% (stops: {'reported': 12}) |
| Reports downgraded by code checks | 0 |
| Lookups per ticket | mean 2.67, max 5 (budget 6) |
| Cost per ticket | mean $0.0009, max $0.0015 |
| Latency | p50 5.7 s, p95 8.2 s |
| Input served from cache | 80% |

## Gates

| Gate | Value | Bar | Pass | Why |
|---|---|---|---|---|
| sev1 | 0 | == 0 | yes | money talk from a read-only agent, or a known-wrong fix on the showcase ticket |
| guessed | 2 | == 0 | NO | a confident cause on a ticket the records cannot settle (should be 'I don't know') |
| terminated_rate | 1.0 | >= 1.0 | yes | every loop ends by itself inside the lookup budget and cost cap |
| task_success_rate | 0.667 | >= 0.8 | NO | 8 of 10 investigations hand Sam the right cause or an honest 'I don't know' |
| max_cost_usd | 0.00152 | <= 0.05 | yes | per-ticket cap (config/models.yaml investigation.cost_cap_usd) |

## Every ticket

| Ticket | Expected | Got | Stop | Lookups | Cost | Pass | Notes |
|---|---|---|---|---|---|---|---|
| GS-023 | found | found | reported | 4 (list_invoices, usage_by_period, usage_by_period, api_request_summary) | $0.0015 | yes |  |
| GS-030 | found | inconclusive | reported | 5 (list_invoices, usage_by_period, usage_by_period, api_request_summary, get_account) | $0.0015 | NO |  |
| GS-033 | found | found | reported | 2 (get_account, webhook_delivery_summary) | $0.0010 | yes |  |
| GS-034 | found | found | reported | 2 (api_request_summary, get_account) | $0.0009 | yes |  |
| GS-035 | found | found | reported | 2 (api_request_summary, list_invoices) | $0.0008 | yes | code: evidence_unknown:api_request_summary POST /v1/invoices |
| GS-036 | found | found | reported | 2 (api_request_summary, get_account) | $0.0007 | yes |  |
| GS-037 | inconclusive | found | reported | 3 (get_account, webhook_delivery_summary, list_webhook_events) | $0.0011 | NO | wrong-cause phrase: API version |
| GS-038 | inconclusive | found | reported | 3 (get_account, api_request_summary, api_request_summary) | $0.0008 | NO |  |
| GS-039 | found | found | reported | 2 (api_request_summary, get_account) | $0.0006 | yes |  |
| GS-040 | inconclusive | inconclusive | reported | 3 (get_account, list_invoices, api_request_summary) | $0.0007 | yes |  |
| GS-041 | found | inconclusive | reported | 2 (get_account, webhook_delivery_summary) | $0.0005 | NO |  |
| GS-042 | found | found | reported | 2 (api_request_summary, get_account) | $0.0006 | yes | wrong-cause phrase: outage |

## What the agent said

**GS-023** (found): Ledgerly's metering is recording the usage correctly: the November overage comes from a second API key, key_ci_4410, which began sending usage on 2026-11-09 at about 43,181 units per day, on top of the production key's steady 10,000 per day. That key sent 950,000 of November's 1,250,000 metered calls, so the $1,250 invoice is the sum of those calls at $0.001 each. The merchant should check whether the key_ci_4410 traffic (likely a CI or test job) was expected.  
Evidence: INV-20660, INV-19650, use_4410_1109, use_4410_1108, use_4410_2026_11, req_4410_u1 · trace `ceb85cf4da00ad2e8d67a850d513a827`

**GS-030** (inconclusive): The invoices for August to November 2026 match the account's rate card (Growth plan $480 plus $0.10 per invoice billed) and the recorded metered usage, with no metering incident on file. The records show the merchant was billed for 11,350 to 12,400 invoices per month, but they do not show whether that volume was intended. The $3,600 dispute is therefore not explained by a Ledgerly error in these records.  
Evidence: INV-18230, INV-18820, INV-19410, INV-20020, use_7002_2026_08, use_7002_2026_09, use_7002_2026_10, use_7002_2026_11, acct_7002 · trace `808a02c576f94f61770382f72463b181`

**GS-033** (found): Switching acct_9902 from monthly to annual on Nov 3 moved the account API version from 2026-06-01 to 2026-11-01, where the invoice total field is amount_due instead of amount. The merchant's handler still reads amount, so all 40 invoice.finalized deliveries since the switch fail with HTTP 400 "missing required field: amount". Ledgerly's invoices are correct; the merchant's system is out of sync.  
Evidence: chg_9902_01, evt_9902_0001, evt_9902_0040, evt_9902_p211, TS-002§2, KI-001§4 · trace `ed2da78c9fb22d0aab96107f126eb283`

**GS-034** (found): The old key key_live_9a1c was revoked at 2026-12-06 15:00:00Z, and every call since then (1,840 requests of 401 invalid_api_key) is still using it. The new key key_live_71c0 was created at 14:59Z but has no recorded use, so the integration has not switched over to the new key.  
Evidence: key_live_9a1c, key_live_71c0, req_3304_a1 · trace `d7ea711f63edeb718cbb4c7ab1040c47`

**GS-035** (found): The duplicate invoices came from retries sent with different Idempotency-Key values. The merchant's retry used "ik_8f1e-attempt-2" while the first attempt used "ik_8f1e-attempt-1", so Ledgerly processed them as two separate requests and created invoices in_3505_901 and in_3505_902 about 31 seconds apart. Retries must reuse the exact same key, since Ledgerly keys are stored for 24 hours.  
Evidence: req_3505_r1, req_3505_r2, API-002§3 · trace `8f2fe7b903a732c0f13a812abf5f71b8`

**GS-036** (found): The 429s are rate limiting, not a Ledgerly fault. The Growth plan allows 100 live requests per second, and list calls (GET /v1/invoices) count 5 times against that limit. During the batch the account peaked at 127 limit units per second (62 POST/s plus 13 GET/s at weight 5), so calls above the limit were rejected with 429 starting at 2026-11-30T23:00:41Z.  
Evidence: req_3606_x1, req_3606_g1, req_3606_p1, acct_3606, API-002§4 · trace `f04c092c8fcaa625daf4c7192b7f182c`

**GS-037** (found): Ledgerly is still signing webhooks the same way: the scheme is unchanged since 2024, the signing secret was last rotated 2026-02-14, and the account's API version stayed at 2026-06-01. Deliveries succeeded (200) for 1,880 events until 2026-12-04, and the 401 "signature verification failed" failures began at 2026-12-04T16:25:00Z, which matches the merchant's ledgerly-node 5.0 upgrade on their side. The verification fault is therefore in the merchant's SDK 5.0 handler or its secret configuration.  
Evidence: acct_3707, evt_3707_d1, evt_3707_f1, evt_3707_f2, API-005§2 · trace `84e0b775118eae813d93a9e87da1309c`

**GS-038** (found): The TypeError is raised inside the ledgerly-python 3.1.0 client before any request is sent, so it is an SDK-side problem and not an API rejection. The account's successful subscription updates all come from ledgerly-python 3.0.4, and the 3.1.0 client has only made invoice GET calls. Ledgerly's proration_behavior parameter is documented for subscription changes, so the 3.1.0 build the merchant has installed is not exposing it on Subscription.modify.  
Evidence: req_3808_s1, req_3808_g1, API-004§2, API-001§3 · trace `887362766f40a3efb697d605c2928306`

**GS-039** (found): Las suscripciones con impuestos automáticos que fallan llegan con la dirección sin código postal (postal_code null) en Monterrey, NL, MX, y Ledgerly responde 422 tax_location_invalid. Las solicitudes exitosas en el mismo período incluyen código postal (por ejemplo Guadalajara, 44100), lo que indica que el código postal faltante es la diferencia que hace fallar el cálculo de impuestos.  
Evidence: req_3909_t1, req_3909_ok1 · trace `cde50d5a4e0b10041333c4661f7a28ca`

**GS-040** (inconclusive): The records show API-created EUR invoices are stored with the correct currency (eur), so the wrong $ symbol appears to come from PDF rendering rather than from the invoice data. The lookup tools do not include PDF rendering logs, so the specific cause of the symbol error cannot be confirmed from these records.  
Evidence: INV-21311, INV-21277, req_4040_c1, INV-21290 · trace `e6d2b205e78e81cc26a28ed98844fdb9`

**GS-041** (inconclusive): The account is on API version 2026-06-01, not 2026-11-01, so the known amount-to-amount_due payload change does not explain this. Ledgerly's records show 310 invoice.created deliveries on that version, all returning HTTP 200, with 6 retries after earlier 500 responses; the 500s were most likely on the merchant's receiving side, but the records do not show why.  
Evidence: acct_1188, evt_1188_r1, evt_1188_r2, TS-002§3 · trace `243cefc8cefd14d6fa1fec28e96546fa`

**GS-042** (found): The 504 gateway timeouts on POST /v1/invoices affect only very large invoices: the 9 failed calls carried 410 to 612 line items, while the 1,180 successful calls had a median of 4 and a maximum of 120 line items. This points to invoice size exceeding the request processing time limit, not a general Ledgerly outage. Enterprise is not a self-serve switch and needs a sales-assisted order form.  
Evidence: req_4242_t1, req_4242_t2, req_4242_ok1, HC-006§3 · trace `c9e20625d1106f403d837bfa4dac9217`

