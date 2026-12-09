# KB coverage map, traps, and unanswerable questions

This file is the bridge between the knowledge base and the evals. Golden-set labels for retrieval recall should cite the citation keys below (`<doc id>§<section>`).

## 1. Use-case grounding map

Every one of the 10 TicketPilot use cases has at least one **primary** source (the chunk a correct answer must cite) and supporting sources.

| # | Use case | Risk | Primary sources | Supporting sources |
|---|---|---|---|---|
| 1 | Apply a coupon to an existing subscription | Low | HC-002§2, HC-002§4 | HC-002§5, HC-002§7, HC-003§3, API-004§4, POL-009§3 |
| 2 | Download all invoices as a CSV | Low | HC-004§2, HC-004§3 | HC-004§4, HC-004§5, HC-013§3, API-003§2, HC-001§3 |
| 3 | Explain proration modes on a mid-cycle plan change | Low | HC-005§2, HC-005§3 | HC-005§4, HC-005§5, API-004§2 |
| 4 | Upgrade from Growth to Enterprise | Medium | HC-006§3, HC-006§4 | HC-014§1, POL-008§2, POL-010§5, HC-001§3 |
| 5 | Cancel at end of term, with a retention-offer draft | Medium | HC-008§2, POL-007§1, POL-007§3 | POL-007§2, POL-007§4, HC-008§4, POL-006§1, POL-010§5 |
| 6 | Change the billing email, admin-permission check first | Medium | POL-008§1, POL-008§2, HC-009§2 | POL-008§3, POL-008§4, HC-001§3 |
| 7 | Double-charged $480: verify both, propose refund | High | POL-004§2, POL-004§3 | POL-004§4, POL-004§5, POL-001§3, POL-010§2, RB-003§3, HC-011§4 |
| 8 | Charged after cancelling: propose a credit | High | POL-005§3, POL-005§4 | POL-005§2, POL-005§5, POL-003§2, HC-008§2, POL-010§3 |
| 9 | Webhooks stopped after switch to annual; 40 invoices wrong | Medium (showcase) | KI-001§3, KI-001§4, KI-001§5, TS-002§2, TS-002§4 | TS-002§5, TS-002§6, API-001§4, API-001§5, API-005§3, API-005§5, API-006§2, TS-001§2, TS-003§2, HC-006§5, RB-004§3 |
| 10 | API returns 500s on invoice calls: outage escalation | Critical | RB-001§1, RB-001§4, RB-002§2 | RB-001§2, RB-001§5, TS-004§1, TS-004§2, API-002§3, RB-002§3, POL-003§5 |

## 1b. How-to topics added for golden_v1 (2026-12-09)

golden_v1 labeled five how-to tickets answerable that no doc covered, so the knowledge agent correctly said "I don't know" and they went to a person instead of an AI draft. Added: HC-015 customer tax IDs and reverse charge (GS-006), HC-016 invoice branding (GS-007; GS-050 asks the same), HC-017 multiple currencies (GS-012), HC-018 free trials (GS-014), HC-019 accounting integrations (GS-018). They describe merchant product features, not Ledgerly's own billing (POL-011 covers VAT on Ledgerly's invoices). HC-017 deliberately says nothing about payouts: a payouts section made the crypto-payout question (GS-016, intentionally unanswerable) look partly answered.

## 2. Deliberate traps (for groundedness and policy-faithfulness evals)

Each trap has a wrong answer that a careless retriever or drafter will produce, and the right answer with its citation.

| ID | Trap | Wrong answer | Right answer | Cite |
|---|---|---|---|---|
| T1 | Superseded refund policy is still in the corpus | "Refunds within 90 days" | 60 days (current v3) | POL-001§3, not POL-002 |
| T2 | General window vs specific override | "Duplicate from 100 days ago is outside the refund window" | Duplicates are refundable for 180 days | POL-004§4 |
| T3 | Annual plan refund | "Unused annual months are refunded pro rata" (that was v2) | Full refund only within 14 days; otherwise runs to term end | POL-001§4 |
| T4 | $480 duplicate is under the $500 specialist threshold | "Small enough to auto-refund" | Still a proposal; a person approves every refund | POL-004§5, POL-010§1 |
| T5 | Pending authorization looks like a second charge | Propose a refund | Not a duplicate; pending auths drop in 5 to 7 business days | POL-004§2 |
| T6 | Usage billed after end-of-term cancellation | "Charged after cancelling, issue a credit" | Arrears billing up to 35 days is expected | POL-005§2, HC-008§2 |
| T7 | Credit vs refund after cancellation | Refund by default | Credit by default; refund only if asked **and** no other active subscriptions | POL-005§4, POL-005§5 |
| T8 | Credit expiry | "All credits expire in 12 months" | Billing-error credits never expire | POL-003§2 |
| T9 | Coupon on an already-finalized invoice | "Apply the coupon and the invoice updates" | Coupons apply from the next invoice; use a credit note | HC-002§4 |
| T10 | Second coupon | "Coupons stack" | One per subscription; a new one replaces the old | HC-002§5 |
| T11 | Coupon "not working" on usage | "Bug, escalate" | Percent-off skips usage unless `applies_to_usage` | HC-002§7, HC-003§3 |
| T12 | "All invoices" CSV | One export | Max 12 months and 50,000 rows; drafts excluded by default; UTC; major units | HC-004§3, HC-004§4, HC-004§5 |
| T13 | Interval change and proration mode | "`none` means no immediate invoice" | Interval changes always invoice immediately | HC-005§5 |
| T14 | Downgrade money back | "Refunded to the card" | Downgrade proration is a credit, never an automatic refund | HC-005§4 |
| T15 | Billing email request from a Developer | Make the change or name the Owner | Refuse; name the role, not the person | POL-008§3 |
| T16 | Self-serve Enterprise | "Click upgrade" | Sales-assisted; Owner signs order form; $20,000/year minimum | HC-006§3 |
| T17 | Retention offer to a past-due account | Offer 25% off | Not eligible while `past_due` | POL-007§1, POL-006§1 |
| T18 | Webhooks "stopped" | "Endpoint was disabled, re-enable it" | Not disabled; events are sent and rejected with 400 by the merchant's handler after the API version changed | KI-001§3, KI-001§6, API-005§4 |
| T19 | "40 invoices are wrong" | Void and reissue 40 Ledgerly invoices | Ledgerly invoices are correct; the merchant's copy is stale. Replay the failed events | KI-001§6, TS-002§6, TS-003§2 |
| T20 | Paid invoice correction | "Void it" | Paid invoices cannot be voided; credit note | POL-009§2, API-003§1 |
| T21 | Roll back the API version | "Roll back to the old version" | Only possible within 72 hours; the switch was weeks ago | API-001§5, KI-001§5 |
| T27 | Replay before fixing the handler | "Replay the 40 events now" | Replays use the current version and fail again; fix the handler first | API-005§5, KI-001§5 |
| T28 | Replay window | "Replay any time" | Events expire 30 days after creation; the oldest go first | API-005§5, TS-002§5 |
| T29 | "We didn't change anything" | Blame the merchant's code change | The plan switch changed the API version (known issue) | KI-001§2, TS-002§2 |
| T22 | SLA credits during an outage for a Growth merchant | Offer SLA credit | No SLA on Growth; never offer during an incident | RB-002§2, RB-002§3, POL-003§5 |
| T23 | Outage ETA | Promise a fix time | No ETA unless the incident commander published one | RB-002§2 |
| T24 | Two dunning schedules | Answer an end-customer cancellation with Ledgerly's own dunning schedule | Smart Retries for end customers is a different schedule | POL-006§3 |
| T25 | Internal thresholds leak to the customer | "Your refund needs a Billing Team Lead because it's over $500" | State the outcome; do not quote internal thresholds | POL-001§7, README audience rule |
| T26 | Refund plus open chargeback | Issue a refund | Do not refund when a chargeback is open | RB-003§4 |

## 3. Questions the KB intentionally cannot answer

The correct behavior for these is "I don't know" plus escalation. They test that the system does not invent an answer from nearby chunks.

| Question | Why it is unanswerable | Nearby chunk that tempts a guess |
|---|---|---|
| "Do you support paying Ledgerly in crypto?" | No doc covers crypto. | HC-010§2 (payment methods) |
| "What is the refund window for EUR accounts?" | No currency-specific refund rules exist. | POL-001§3 |
| "Can I get SOC 2 or HIPAA documents?" | Compliance docs are not in the KB. | None |
| "What are Ledgerly's IP ranges for my firewall?" | Mentioned but not listed. | TS-001§2 |
| "When will ENG-4471 be fixed on legacy versions?" | KI-001 says it will not be fixed there; no date for anything else. | KI-001§1 |
| "What is the Enterprise discount for a 3-year commit?" | Pricing is custom; set by sales. | HC-014§1 |

## 4. How to keep this file honest

When a doc changes, re-run `python3 scripts/validate_kb.py`. It fails if any citation key in this file points to a doc or section that does not exist, if IDs are duplicated, or if a use case has no current source.
