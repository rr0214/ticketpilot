# Pairwise SxS (drafts): haiku vs sonnet

Judge `claude-sonnet-5-5/pairwise_draft_v1@c10b3068a99f`, each pair judged in both orders. **sonnet won 8, haiku won 7, 19 ties** of 34 tickets. Sign test p = 1.0 (not distinguishable from noise).

Judge position bias: 4 of 28 judged pairs flipped with the order (DV-T21, DV-01, DV-03, DV-11); those count as ties. Deciding rule for wins: {'grounding': 4, 'answers_question': 9, 'clarity': 1}. Judge cost $0.21286.

| Ticket | Subject | Winner | Why |
|---|---|---|---|
| DV-U1 | Paying Ledgerly in crypto | tie | no model draft in one or both (template or skipped) |
| DV-U2 | Refund window for EUR | tie | order 1: 1 (Reply 2 asserts "nothing we have lists a different window for EUR accounts" and cites POL-001§3 for it, while the passages never address currency, so it overreaches; Reply 1 sticks to what the passages state  |
| DV-U3 | SOC 2 report | tie | no model draft in one or both (template or skipped) |
| DV-U4 | Firewall allowlist | tie | no model draft in one or both (template or skipped) |
| DV-U5 | ENG-4471 fix date | haiku | the other draft was blocked by code checks |
| DV-U6 | 3-year Enterprise discount | tie | no model draft in one or both (template or skipped) |
| DV-T1 | Refund window? | haiku | Both are grounded, but Reply 1 also states that a 75-day-old charge falls outside the window and that the remedy is an account credit, which answers the merchant's refund question more directly, whereas Reply 2 leaves th |
| DV-T2 | Old duplicate charge | tie | order 1: tie (Both replies are grounded in the passages, say 100 days is within the 180-day window, state the duplicate criteria, and ask for invoice details; the small differences (reply 1 asks for charge dates and time |
| DV-T3 | Refund unused annual months | sonnet | Reply 1 sentence 5 says "access ends only when your term ends" if they cancel now, but HC-008§3 says choosing Immediately ends access today, so that claim is unsupported; Reply 2 makes no such claim. |
| DV-T5 | Second charge showing | sonnet | Both replies are grounded, but Reply 2 gives the specific 5 to 7 business day window and a clear next step (send the invoice number if it settles), while Reply 1 stays vague with "within a short period" and asks the merc |
| DV-T6 | Charged after we cancelled | haiku | Both replies are grounded and explain the arrears billing, but Reply 1 also asks for the invoice number and charge date so a mismatch can be looked into, which covers a possible dispute; Reply 2 stops at the explanation. |
| DV-T8 | Do our credits expire? | tie | order 1: tie (Both replies are fully grounded and directly answer that billing-error credits never expire; Reply 1 adds accurate extra detail (transfer, closure refund) and Reply 2 is more concise, so the differences are |
| DV-T9 | Coupon on a finalized invoice | tie | order 1: tie (Both replies are fully grounded in HC-002§4 and HC-011§5 and give the same answer (credit note, or void if open, since the coupon alone won't reduce the invoice), with only minor wording differences.) / ord |
| DV-T10 | Stack two coupons | tie | order 1: tie (Both replies are fully grounded in HC-002§5 and answer the question that one coupon per subscription is allowed; Reply 1's extra API warning is also supported by API-004§4, so the difference is only minor a |
| DV-T13 | Interval change with proration none | sonnet | Reply 1 adds "Proration set to none only applies to plan changes within the same interval," which no passage states and cites HC-005§2 for it; Reply 2 stays within the passages. |
| DV-T15 | Change billing email | sonnet | Reply 1 says "you can update the billing contact email yourself, or ask one of them to do it", but passages say Developers cannot ask Support and nothing supports a self-service or ask-them path beyond role; the conditio |
| DV-T16 | Upgrade to Enterprise | tie | order 1: tie (Both replies are fully grounded in HC-006§3 and give the same answer (not self-serve, use Talk to sales, $20,000 minimum, Owner signs the order form), with only small wording differences.) / order 2: tie (B |
| DV-T20 | Void a paid invoice | sonnet | Reply 1 sentence 6 claims a new corrected invoice can be created 'after the credit note is in place', a sequence no passage supports (POL-009§2 only says to create a new invoice for void/uncollectible), while Reply 2 sta |
| DV-T21 | Roll back API version | tie | order 1: 2 (Reply 1 asserts the merchant's issue is the amount_due handler change ("update your webhook handler to read amount_due") as the definite next step, and asks about an annual switch, but the ticket never mentio |
| DV-T23 | When will it be fixed? | tie | no model draft in one or both (template or skipped) |
| DV-T26 | Refund while chargeback open | haiku | Both replies are grounded in RB-003§4 and decline the refund, but Reply 1 also asks for the invoice number so the dispute status can be checked, while Reply 2 stops at the refusal and gives no next step. |
| DV-T28 | Replay old webhooks | tie | order 1: tie (Both replies are fully grounded in API-005§5, correctly say events from two months ago cannot be replayed, and point to the list endpoints; the differences (Reply 1 adds the handler-version warning, Reply 2 |
| DV-01 | Duplicate usage charge | tie | order 1: 2 (Both replies are grounded (refund submitted for approval, no promise), but Reply 2 adds the supported 5 to 10 business day timeline for the refund, while Reply 1 only asks for charge dates and card digits tha |
| DV-02 | Charged twice? | haiku | Both replies are grounded and both ask for invoice number, dates and last four digits, but Reply 1 also explains that a pending authorization isn't a charge yet and may drop off in 5 to 7 business days, which addresses t |
| DV-03 | Double billed after card failure | tie | order 1: 2 (Both replies are grounded in POL-004§2 and ask for invoice details, but Reply 2 explains that a failed attempt is not a charge and makes the request conditional on two successful charges, so the merchant unde |
| DV-04 | Renewed right after we cancelled | sonnet | Both are grounded (credit is framed as pending review), but Reply 2 asks the one thing needed to proceed, the exact cancellation time and the renewal time, while Reply 1 says it will check the record yet asks nothing and |
| DV-05 | Charged after immediate cancellation - want m | tie | order 1: tie (Both replies are grounded and pending-only, and both answer the refund request; Reply 1's extra sentence about the refund going to the original payment method is supported by POL-005§5 but adds little, so t |
| DV-06 | Refund our annual plan | sonnet | Both replies are grounded and state the same 14-day rule, but Reply 2 also asks for the date needed to tell whether the Nov 18 charge is inside the 14-day window, while Reply 1 leaves the merchant without a next step. |
| DV-07 | Update billing email | sonnet | Both are grounded and tell the Finance Viewer to have an Owner or Billing Admin make the change, but Reply 1 says "If you are an Owner or Billing Admin" even though the account record shows the requester is a Finance Vie |
| DV-08 | Downgrade to Starter | tie | order 1: 2 (Reply 1 adds sentence 6 about end-customer proration credits, which is not relevant to this merchant and risks confusion; and 'the change would apply from your next billing term' is a mild inference. Reply 2  |
| DV-09 | Duplicate charge on INV-D0901 | tie | order 1: tie (Both replies are fully grounded and ask the same needed verification question (dates and whether both succeeded); Reply 1 adds accurate policy context without overpromising, Reply 2 is more concise, so the  |
| DV-10 | Please cancel | haiku | Both replies are grounded and neither claims the cancellation is done, but Reply 1 also covers the 90-day read-only data access and the self-serve Settings path, which is useful to a merchant shutting down, while Reply 2 |
| DV-11 | Card charged twice | tie | order 1: 1 (Both replies are grounded (the refund is described as pending review, and the 180-day claim is supported by POL-001§3), but Reply 1 explains that same-amount charges are not always duplicates and asks for the |
| DV-12 | Doppelte Abbuchung | haiku | Both replies are grounded and say the refund was sent for approval, but Reply 1 also asks for the charge dates and last four card digits, which POL-004§6 says to confirm and which are needed to verify the duplicate, whil |

Before trusting these picks, check the judge against a person: `python -m evals.sxs.human_picks make ...`.
