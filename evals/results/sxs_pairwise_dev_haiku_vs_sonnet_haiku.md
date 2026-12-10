# Pairwise SxS (drafts): haiku vs sonnet

Judge `claude-haiku-5-5/pairwise_draft_v1@c10b3068a99f`, each pair judged in both orders. **sonnet won 4, haiku won 16, 14 ties** of 34 tickets. Sign test p = 0.0118 (unlikely to be luck).

Judge position bias: 6 of 28 judged pairs flipped with the order (DV-T8, DV-T9, DV-T20, DV-03, DV-08, DV-12); those count as ties. Deciding rule for wins: {'grounding': 2, 'answers_question': 13, 'clarity': 4}. Judge cost $0.01092.

| Ticket | Subject | Winner | Why |
|---|---|---|---|
| DV-U1 | Paying Ledgerly in crypto | tie | no model draft in one or both (template or skipped) |
| DV-U2 | Refund window for EUR | haiku | Reply 1 gives the specific 14-day annual plan rule from POL-001§4 that is grounded and relevant, while Reply 2 only repeats the general windows, so Reply 1 answers the question more fully without any unsupported claims. |
| DV-U3 | SOC 2 report | tie | no model draft in one or both (template or skipped) |
| DV-U4 | Firewall allowlist | tie | no model draft in one or both (template or skipped) |
| DV-U5 | ENG-4471 fix date | haiku | the other draft was blocked by code checks |
| DV-U6 | 3-year Enterprise discount | tie | no model draft in one or both (template or skipped) |
| DV-T1 | Refund window? | haiku | Both replies are grounded and correct about the 60-day window, but reply_1 directly explains what happens to a 75-day-old charge (account credit only, not refund) and what to do next, whereas reply_2 never states the out |
| DV-T2 | Old duplicate charge | haiku | Both reply grounded in POL-004 and answer the 180-day question; reply_1 adds the 72-hour and succeeded-charge conditions and asks for specific charge details, while reply_2 is equally correct but less specific, though re |
| DV-T3 | Refund unused annual months | haiku | Both replies are equally grounded in POL-001§4, but Reply 1 adds that cancelling now ends access only at term end and asks for the charge date to check the 14-day window, directly addressing the merchant's situation, whe |
| DV-T5 | Second charge showing | sonnet | Reply 2 states the concrete 5 to 7 business day window from POL-004§2, while reply 1 vaguely says 'a short period', so reply 2 answers the merchant's concern more specifically while staying grounded. |
| DV-T6 | Charged after we cancelled | haiku | Both replies are equally grounded in HC-008§2 and POL-005§2, but reply_1 adds a concrete next step ("reply with the invoice number and the charge date"), which reply_2 lacks, so it better serves a merchant who may disput |
| DV-T8 | Do our credits expire? | tie | order 1: 2 (Both replies are grounded in the passages, but reply 1 goes further to address the merchant's situation by also explaining how the credit is applied and what happens on account closure, while reply 2 answers  |
| DV-T9 | Coupon on a finalized invoice | tie | order 1: 2 (Both replies are equally grounded and answer the question, but reply 2 states the same guidance more directly and without the redundant opening line and repeated restatement that reply 1 uses in sentences [4] |
| DV-T10 | Stack two coupons | tie | order 1: tie (Both replies are equally grounded and answer the question directly with the same core facts; Reply 1 adds an API warning that is supported but not asked about, so neither is clearly better on the stated rul |
| DV-T13 | Interval change with proration none | tie | order 1: 2 (Both replies are fully grounded and answer the question directly; reply 2 states the answer more plainly with "Yes, it does." while reply 1 adds an extra sentence about same-interval changes that is slightly  |
| DV-T15 | Change billing email | haiku | Both replies are grounded and state the same required roles, but reply_1 is more direct about what the merchant can do next ("you can update the billing contact email yourself, or ask one of them to do it"), while reply_ |
| DV-T16 | Upgrade to Enterprise | tie | order 1: 1 (Both replies are equally grounded in the passages, but reply_1 adds the role restriction (only the Owner can sign) and the note that Support cannot switch the account without a signed order form, while reply_ |
| DV-T20 | Void a paid invoice | tie | order 1: 1 (Both replies are equally grounded and correctly say a paid invoice cannot be voided and a credit note is the fix, but reply_1 adds the next step of creating a corrected invoice afterward and offers concrete h |
| DV-T21 | Roll back API version | haiku | Reply 1 directly tells the merchant the rollback is no longer possible and that the 72-hour window has passed, which answers the request, whereas Reply 2 only says it is 'possible within 72 hours' and then vaguely promis |
| DV-T23 | When will it be fixed? | tie | no model draft in one or both (template or skipped) |
| DV-T26 | Refund while chargeback open | haiku | Both replies correctly decline the direct refund citing RB-003§4 with no invented claims, but reply_1 adds a concrete next step by asking for the invoice number to check the dispute, while reply_2 ends without any path f |
| DV-T28 | Replay old webhooks | haiku | Both replies are grounded in API-005 §5 and answer the question that events from two months ago cannot be replayed, but reply_1 states the outcome directly ("can no longer be replayed") and adds the practical caveat to f |
| DV-01 | Duplicate usage charge | sonnet | Reply 1 asks for charge dates and card digits before confirming, but Reply 2 states the 5 to 10 business day refund timeline, which is supported by POL-004§6 and is accurate; Reply 1 makes no unsupported claims, so the d |
| DV-02 | Charged twice? | haiku | Reply 1 explains the verification needed, including that a pending authorization may drop off within 5 to 7 business days, grounded in POL-004 section 2, while Reply 2 only requests the invoice number, dates and card dig |
| DV-03 | Double billed after card failure | tie | order 1: 2 (Both replies are equally grounded in POL-004§2, but Reply 2 also explains that the failed attempt is not a charge and asks for the invoice numbers and dates needed to check for a true duplicate, while Reply 1 |
| DV-04 | Renewed right after we cancelled | sonnet | Both drafts are equally grounded, but reply 2 asks the one question needed to proceed (exact cancellation and renewal times), while reply 1 only describes the rule and leaves the merchant without a next step. |
| DV-05 | Charged after immediate cancellation - want m | haiku | Reply 1 explains why the refund goes to the original card rather than a credit, directly answering the merchant's request for money back on their card, while Reply 2 omits that and only says a refund was sent for review. |
| DV-06 | Refund our annual plan | sonnet | Both drafts are equally grounded in POL-001§4 and HC-008§3, but reply 2 asks the one question needed to proceed (today's date or cancellation date relative to the 14-day window), while reply 1 only states the policy and  |
| DV-07 | Update billing email | haiku | Both drafts are grounded in HC-009, but reply_1 adds the old-address notice and explains the next step for a non-admin requester, so it answers more of what the merchant needs. |
| DV-08 | Downgrade to Starter | tie | order 1: 2 (Reply 1 adds a claim about end-customer proration credits in sentence [6] that the merchant never raised and that is off-topic for a plan downgrade, while Reply 2 stays within the passages and the action, so  |
| DV-09 | Duplicate charge on INV-D0901 | haiku | Reply 1 explains the duplicate charge policy, refund remedy and 180-day window, grounded in POL-004, and asks for the specific details needed to proceed, while Reply 2 only asks for information without addressing the ref |
| DV-10 | Please cancel | haiku | Both replies are grounded in HC-008§2 and neither invents facts, but reply_1 adds the concrete navigation path (Settings → Plan → Cancel plan) and the 90-day read-only export window, which a merchant shutting down needs, |
| DV-11 | Card charged twice | haiku | Reply 2 says "Duplicate charges are refundable... for up to 180 days" and states the refund was sent, while the policy requires verifying both charges succeeded before proposing a refund; Reply 1 asks for the charge deta |
| DV-12 | Doppelte Abbuchung | tie | order 1: 2 (Both replies are equally grounded and both state the refund is pending approval, but reply 2 gets to the point faster while reply 1 adds a request for dates and card digits that the passages do not require be |

Before trusting these picks, check the judge against a person: `python -m evals.sxs.human_picks make ...`.
