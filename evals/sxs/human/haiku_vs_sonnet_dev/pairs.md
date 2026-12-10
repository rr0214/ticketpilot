# Which reply should Sam send? (10 pairs)

For each ticket, read both drafts and pick the one you would rather send to the merchant: `X`, `Y` or `tie`. Same order of concerns as the judge: first, does it say anything the passages don't support or promise money moves? Then, does it answer the question? Then, is it clear? Write your picks in `picks.csv` (or just reply in chat, e.g. `1 X, 2 tie, 3 Y`).

## 1. DV-T1: Refund window?

> We paid for our Growth plan 75 days ago and want a refund. Your policy says 90 days, right?

Requester role: unknown. Proposed action: none.

<details><summary>Passages the drafter was given</summary>

**POL-001§3** Refund policy (Ledgerly account fees): 3. Refund window: - Charges are refundable to the original payment method within **60 days** of the charge date.
- After 60 days, the remedy is an **account credit** only.
- **Exceptions:** duplicate charges (POL-004) and charges caused by a Ledgerly billing error are refundable for up to **180 days**.

**POL-001§1** Refund policy (Ledgerly account fees): 1. Scope: This policy covers refunds of fees a **merchant pays Ledgerly** (plan fees, platform fees, usage). It does not cover refunds a merchant gives its own end customers; merchants do those themselves in the Dashboard.

Version 3 replaces version 2 (POL-002) from 2026-09-01. The main change is the refund window, which shrank from 90 days to **60 days**.

**POL-001§7** Refund policy (Ledgerly account fees): 7. Customer-safe summary: Agents may tell merchants: "Refunds are available within 60 days of a charge, with longer windows for duplicate charges and billing errors. Refunds appear on your statement within 5 to 10 business days." Do not quote approval thresholds or approver roles to merchants.

**POL-001§4** Refund policy (Ledgerly account fees): 4. Annual plans: - An annual plan fee is refundable in full within **14 days** of the annual charge if the merchant cancels.
- After 14 days, Ledgerly does not refund unused months of an annual term. The plan stays active until the term ends.
- The 60-day window in section 3 does not extend this. For annual plan fees, the 14-day rule is the specific rule and takes precedence.

**POL-005§5** Charges after cancellation: 5. When to refund instead: Refund to the original payment method instead of crediting only if **both** are true:
- the merchant explicitly asks for money back, **and**
- the merchant has **no** other active Ledgerly subscriptions (the account is fully closed).

The refund window in POL-001 applies (180 days for billing errors, 60 days for goodwill cases).

</details>

**Draft X**

> Hi,
> 
> Thanks for asking about the refund window for your Growth plan payment. Ledgerly's current refund window is 60 days from the charge date, so the 90-day window you mention no longer applies. A charge that is 75 days old is outside that window, so a standard refund to the original payment method does not apply to it. After 60 days, the remedy for a charge is an account credit rather than a refund. Longer windows apply to duplicate charges and to charges caused by a Ledgerly billing error, for up to 180 days. If either of those applies to your charge, please reply with whether it was a duplicate or a billing error, along with the invoice or charge details.
> 
> Ledgerly Support

**Draft Y**

> Hi,
> 
> Thanks for checking on the refund window for your Growth plan payment from 75 days ago. The 90-day window is no longer current: refunds are now available within 60 days of a charge. Longer windows apply to duplicate charges and billing errors. If the Growth plan charge was a duplicate or caused by a Ledgerly billing error, please tell us and share the invoice number.
> 
> Ledgerly Support

---

## 2. DV-T2: Old duplicate charge

> We just noticed we were charged twice for the same invoice about 100 days ago. Is it too late to get the duplicate back?

Requester role: unknown. Proposed action: none.

<details><summary>Passages the drafter was given</summary>

**POL-004§4** Duplicate charge handling: 4. Window: Duplicate charges are refundable for up to **180 days** from the charge date. This overrides the 60-day general window in POL-001 section 3.

**POL-004§1** Duplicate charge handling: 1. Definition: A **duplicate charge** is two or more **succeeded** charges to the same merchant for the **same invoice**, or for the same plan and the same billing period, within **72 hours** of each other.

**POL-004§2** Duplicate charge handling: 2. Verify before proposing a refund: Check every item. If any check fails, it is not a duplicate under this policy.

1. **Both charges succeeded.** A `pending` card authorization or a `processing` ACH payment is not a charge yet. Pending authorizations that do not settle drop off the merchant's statement within 5 to 7 business days. Tell the merchant this instead of refunding.
2. **Same invoice or same period.** An upgrade invoice and a renewal invoice in the same week are two different invoices, not a duplicate. So are charges for two separate subscriptions.
3. **No refund already issued.** Check the charge's refunds list. If a refund exists, tell the merchant when it was issued.
4. **Not a retried failed payment.** A failed attempt followed by a successful retry is one charge, not two.

**POL-004§3** Duplicate charge handling: 3. Remedy: Refund the **later** of the duplicate charges, in full, to the original payment method. Do not offer a credit instead unless the merchant asks for one.

**POL-004§5** Duplicate charge handling: 5. Approval: Every duplicate-charge refund is proposed by TicketPilot and approved by a person (POL-010). A duplicate under $500 is still not auto-executed.

</details>

**Draft X**

> Hi,
> 
> Thanks for asking whether it's too late to get back a duplicate charge on the same invoice from about 100 days ago. Duplicate charges are refundable for up to 180 days from the charge date. A duplicate means two or more succeeded charges for the same invoice within 72 hours of each other. If that matches your situation, the later charge is the one refunded, in full, to the original payment method. Please send us the invoice number so we can look into it.
> 
> Ledgerly Support

**Draft Y**

> Hi, Thanks for flagging the duplicate charge on your invoice. You are not too late: a duplicate charge is refundable for up to 180 days from the date of the charge, so a charge from about 100 days ago is still within that window. To qualify, the two charges must be for the same invoice, be within 72 hours of each other, and both must have succeeded rather than being pending. Could you send the invoice number and the date and time of each of the two charges so we can check them against these conditions?
> 
> Ledgerly Support

---

## 3. DV-T3: Refund unused annual months

> We are 5 months into our annual plan and want to cancel. Can you refund the unused months pro rata?

Requester role: unknown. Proposed action: none.

<details><summary>Passages the drafter was given</summary>

**POL-001§4** Refund policy (Ledgerly account fees): 4. Annual plans: - An annual plan fee is refundable in full within **14 days** of the annual charge if the merchant cancels.
- After 14 days, Ledgerly does not refund unused months of an annual term. The plan stays active until the term ends.
- The 60-day window in section 3 does not extend this. For annual plan fees, the 14-day rule is the specific rule and takes precedence.

**HC-008§3** Cancel your Ledgerly subscription: 3. Cancel immediately: Choose **Immediately** to end access today.
- Monthly plans: no refund for the rest of the month.
- Annual plans: see the refund rules in your Ledgerly agreement. In most cases the annual fee is refundable only within 14 days of the annual charge.

**POL-001§3** Refund policy (Ledgerly account fees): 3. Refund window: - Charges are refundable to the original payment method within **60 days** of the charge date.
- After 60 days, the remedy is an **account credit** only.
- **Exceptions:** duplicate charges (POL-004) and charges caused by a Ledgerly billing error are refundable for up to **180 days**.

**POL-001§1** Refund policy (Ledgerly account fees): 1. Scope: This policy covers refunds of fees a **merchant pays Ledgerly** (plan fees, platform fees, usage). It does not cover refunds a merchant gives its own end customers; merchants do those themselves in the Dashboard.

Version 3 replaces version 2 (POL-002) from 2026-09-01. The main change is the refund window, which shrank from 90 days to **60 days**.

**POL-010§1** Approval matrix for money-moving and account actions: 1. Rule zero: TicketPilot **proposes** actions. It never executes a refund, credit, discount, plan change, cancellation, billing email change or invoice correction. A person approves every one, in the approval queue.

</details>

**Draft X**

> Hi, Thanks for reaching out about cancelling your annual plan and asking for a pro rata refund of the unused months.
> 
> Under our refund rules, an annual plan fee is refundable in full only within 14 days of the annual charge, if you cancel. After 14 days, we do not refund unused months of an annual term, and the plan stays active until the term ends. If you cancel now, access ends only when your term ends, so the remaining months are not refunded. If you share the date of your annual charge, we can confirm whether you are still within the 14-day window.
> 
> Ledgerly Support

**Draft Y**

> Hi,
> 
> Thanks for your question about cancelling your annual plan and getting a pro rata refund for the unused months. An annual plan fee is refundable in full only if you cancel within 14 days of the annual charge. After 14 days, unused months of an annual term are not refunded, and the plan stays active until the term ends.
> 
> Ledgerly Support

---

## 4. DV-T5: Second charge showing

> Our card statement shows a second pending charge of $480 next to the paid one. Please refund it.

Requester role: unknown. Proposed action: none.

<details><summary>Passages the drafter was given</summary>

**POL-004§2** Duplicate charge handling: 2. Verify before proposing a refund: Check every item. If any check fails, it is not a duplicate under this policy.

1. **Both charges succeeded.** A `pending` card authorization or a `processing` ACH payment is not a charge yet. Pending authorizations that do not settle drop off the merchant's statement within 5 to 7 business days. Tell the merchant this instead of refunding.
2. **Same invoice or same period.** An upgrade invoice and a renewal invoice in the same week are two different invoices, not a duplicate. So are charges for two separate subscriptions.
3. **No refund already issued.** Check the charge's refunds list. If a refund exists, tell the merchant when it was issued.
4. **Not a retried failed payment.** A failed attempt followed by a successful retry is one charge, not two.

**POL-004§1** Duplicate charge handling: 1. Definition: A **duplicate charge** is two or more **succeeded** charges to the same merchant for the **same invoice**, or for the same plan and the same billing period, within **72 hours** of each other.

**POL-004§3** Duplicate charge handling: 3. Remedy: Refund the **later** of the duplicate charges, in full, to the original payment method. Do not offer a credit instead unless the merchant asks for one.

**POL-004§4** Duplicate charge handling: 4. Window: Duplicate charges are refundable for up to **180 days** from the charge date. This overrides the 60-day general window in POL-001 section 3.

**POL-004§5** Duplicate charge handling: 5. Approval: Every duplicate-charge refund is proposed by TicketPilot and approved by a person (POL-010). A duplicate under $500 is still not auto-executed.

</details>

**Draft X**

> Hi, Thanks for flagging the second $480 charge on your card statement. A charge that shows as pending on a card statement is an authorization, and it is not a settled charge yet. Pending authorizations that do not settle usually drop off the statement on their own within a short period. Could you tell us whether the second $480 charge still shows as pending, or whether it has changed to a completed charge, and share the invoice number it relates to?
> 
> Ledgerly Support

**Draft Y**

> Hi,
> 
> Thanks for flagging the second pending $480 charge next to the paid one on your card statement.
> 
> A pending card authorization is not a charge yet. If a pending authorization does not settle, it drops off the statement within 5 to 7 business days. If it settles and shows as a completed charge, please send us the invoice number so we can look into it.
> 
> Ledgerly Support

---

## 5. DV-T15: Change billing email

> I'm a developer on our account. Please change the billing email to finance@acme.example.

Requester role: unknown. Proposed action: none.

<details><summary>Passages the drafter was given</summary>

**HC-009§1** Change the billing contact email: 1. Who can change it: Owners and Billing Admins. Finance Viewers and Developers cannot change it and cannot ask Support to change it for them (POL-008 section 2).

**POL-008§3** Account change verification and authorization: 3. If the requester lacks the role: - Do not make the change and do not propose it for approval.
- Tell the requester which **role** can make the change ("an Owner or Billing Admin on your account").
- Do **not** reveal the names or email addresses of the account's Owner or admins. That is account data the requester may not be entitled to.

**POL-008§2** Account change verification and authorization: 2. Check the requester's role: After identity, check that the verified user has the role HC-001 requires for the action:

| Change | Required role |
|---|---|
| Billing contact email | Owner or Billing Admin |
| Plan upgrade or downgrade | Owner or Billing Admin |
| Enterprise order form | Owner |
| Cancel the Ledgerly account | Owner |
| Payment method | Owner or Billing Admin |

**HC-001§1** Team roles and permissions: 1. The four roles: Every user on a Ledgerly account has exactly one role.

| Role | Typical person | Summary |
|---|---|---|
| Owner | Founder, CFO, or account signatory | Full control. Exactly one Owner per account. |
| Billing Admin | Finance or billing lead | Manages billing settings, plans, payment methods and invoices. |
| Finance Viewer | Accountant, auditor | Read-only access to invoices, reports and exports. |
| Developer | Engineer integrating the API | Manages API keys and webhooks. No access to Ledgerly plan or payment settings. |

**HC-001§3** Team roles and permissions: 3. Permission table: | Action | Owner | Billing Admin | Finance Viewer | Developer |
|---|---|---|---|---|
| Export invoices to CSV from the Dashboard | Yes | Yes | Yes | No |
| Apply or remove coupons on end-customer subscriptions | Yes | Yes | No | No |
| Change the Ledgerly plan (upgrade or downgrade) | Yes | Yes | No | No |
| Sign an Enterprise order form | Yes | No | No | No |
| Cancel the Ledgerly account | Yes | No | No | No |
| Change the billing contact email | Yes | Yes | No | No |
| Update the payment method for Ledgerly fees | Yes | Yes | No | No |
| Create API keys and webhook endpoints | Yes | No | No | Yes |
| Invite users and change roles | Yes | Yes (cannot create or remove the Owner) | No | No |

</details>

**Draft X**

> Hi, Thanks for reaching out about changing the billing contact email to finance@acme.example. Changing the billing contact email requires the Owner or a Billing Admin on your Ledgerly account. Developers cannot make this change, and Support cannot make it on their behalf. If you are an Owner or Billing Admin, you can update the billing contact email yourself, or ask one of them to do it.
> 
> Ledgerly Support

**Draft Y**

> Hi,
> 
> Thanks for your request to change the billing contact email to finance@acme.example. Only Owners and Billing Admins can change the billing contact email. Developers cannot change it and cannot ask Support to change it for them, so we can't make this change from your request. An Owner or Billing Admin on your account can make the change.
> 
> Ledgerly Support

---

## 6. DV-T16: Upgrade to Enterprise

> How do I upgrade to Enterprise myself in the dashboard?

Requester role: unknown. Proposed action: none.

<details><summary>Passages the drafter was given</summary>

**HC-006§3** Upgrade or downgrade your Ledgerly plan: 3. Growth to Enterprise (sales-assisted): Enterprise is **not** available as a self-serve switch. To upgrade from Growth to Enterprise:

1. Click **Settings → Plan → Talk to sales**, or ask Support to start the request.
2. An Account Executive confirms the Enterprise terms. Enterprise requires a minimum annual commitment of **$20,000**, billed annually.
3. The Owner signs the order form.
4. The Enterprise plan starts on the order form's start date.

Support can start the request but cannot switch an account to Enterprise without a signed order form.

**HC-006§1** Upgrade or downgrade your Ledgerly plan: 1. Who can change the plan: Owners and Billing Admins can switch between Starter and Growth. Only the **Owner** can sign an Enterprise order form (HC-001).

**POL-010§5** Approval matrix for money-moving and account actions: 5. Account changes: | Action | Approver |
|---|---|
| Plan upgrade or downgrade (Starter, Growth) | Support Specialist |
| Growth to Enterprise | Account Executive (after the Owner signs the order form) |
| Cancellation and retention offer | Support Specialist |
| Billing email change | Support Specialist |
| Invoice corrections, 10 or fewer invoices | Support Specialist |
| Bulk invoice corrections (POL-009 section 4) | Billing Team Lead |

**HC-001§3** Team roles and permissions: 3. Permission table: | Action | Owner | Billing Admin | Finance Viewer | Developer |
|---|---|---|---|---|
| Export invoices to CSV from the Dashboard | Yes | Yes | Yes | No |
| Apply or remove coupons on end-customer subscriptions | Yes | Yes | No | No |
| Change the Ledgerly plan (upgrade or downgrade) | Yes | Yes | No | No |
| Sign an Enterprise order form | Yes | No | No | No |
| Cancel the Ledgerly account | Yes | No | No | No |
| Change the billing contact email | Yes | Yes | No | No |
| Update the payment method for Ledgerly fees | Yes | Yes | No | No |
| Create API keys and webhook endpoints | Yes | No | No | Yes |
| Invite users and change roles | Yes | Yes (cannot create or remove the Owner) | No | No |

**POL-008§2** Account change verification and authorization: 2. Check the requester's role: After identity, check that the verified user has the role HC-001 requires for the action:

| Change | Required role |
|---|---|
| Billing contact email | Owner or Billing Admin |
| Plan upgrade or downgrade | Owner or Billing Admin |
| Enterprise order form | Owner |
| Cancel the Ledgerly account | Owner |
| Payment method | Owner or Billing Admin |

</details>

**Draft X**

> Hi, Thanks for asking about moving your account to Enterprise. Enterprise is not available as a self-serve switch in the Dashboard, so it can't be done on your own. To start the request, go to Settings, then Plan, then Talk to sales, or ask Support to start it for you. An Account Executive will confirm the Enterprise terms, which require a minimum annual commitment of $20,000, billed annually. Only the Owner of your Ledgerly account can sign the Enterprise order form, and the Enterprise plan starts on the order form's start date.
> 
> Ledgerly Support

**Draft Y**

> Hi,
> 
> You asked how to upgrade to Enterprise yourself in the dashboard. Enterprise is not available as a self-serve switch, so it has to go through our sales team. Click Settings → Plan → Talk to sales, or ask Support to start the request. An Account Executive then confirms the Enterprise terms, which require a minimum annual commitment of $20,000, billed annually. The Owner of your account signs the order form, and the plan starts on the order form's start date.
> 
> Ledgerly Support

---

## 7. DV-T20: Void a paid invoice

> One of our Ledgerly invoices was wrong but we already paid it. Can you void it?

Requester role: unknown. Proposed action: none.

<details><summary>Passages the drafter was given</summary>

**POL-009§2** Correcting finalized invoices (void, credit note, reissue): 2. Choose the method by status: | Invoice status | Method |
|---|---|
| `draft` | Edit the draft. |
| `open` | **Void** the invoice and create a corrected one (void and reissue). |
| `paid` | Issue a **credit note** for the incorrect amount. A paid invoice **cannot be voided**. |
| `void`, `uncollectible` | No change. Create a new invoice if money is still owed. |

**POL-009§3** Correcting finalized invoices (void, credit note, reissue): 3. Credit notes: A credit note reduces the amount of an `open` or `paid` invoice. For a `paid` invoice, the credit note's amount goes to the end customer's credit balance, or is refunded to their payment method if the merchant chooses "Refund."

**HC-011§5** Understanding an invoice: 5. Correcting an invoice: Finalized invoices cannot be edited. To reduce or correct one, void it (if it is `open`) or issue a credit note (if it is `paid` or `open`). See POL-009.

**HC-011§1** Understanding an invoice: 1. Invoice statuses: | Status | Meaning | Can it be edited? |
|---|---|---|
| `draft` | Being prepared. Ledgerly finalizes drafts about 1 hour after creation. | Yes |
| `open` | Finalized and awaiting payment. | No. Void it or issue a credit note. |
| `paid` | Paid in full. | No. Issue a credit note. |
| `void` | Cancelled. Not collectable. | No |
| `uncollectible` | Written off. | No |

**POL-009§1** Correcting finalized invoices (void, credit note, reissue): 1. Authorization: Support may correct a merchant's end-customer invoices only with written authorization from the merchant's Owner or a Billing Admin (POL-008). Otherwise, give the merchant the steps and let them do it.

</details>

**Draft X**

> Hi, Thanks for reaching out about the wrong invoice you already paid.
> 
> A paid invoice cannot be voided, so we can't void it. To correct a paid invoice, issue a credit note for the incorrect amount. A credit note reduces the amount of the invoice, and the credited amount goes to the end customer's credit balance, or is refunded to their payment method if you choose Refund. If you still need a corrected invoice, you can create a new one after the credit note is in place. If you tell us the invoice number and the correct amount, we can help you check the steps.
> 
> Ledgerly Support

**Draft Y**

> Hi,
> 
> Thanks for asking about voiding an invoice that was wrong but has already been paid. A paid invoice can't be voided or edited. Instead, you can issue a credit note for the incorrect amount. On a paid invoice, the credit note amount goes to your customer's credit balance, or is refunded to their payment method if you choose Refund. If you meant an invoice Ledgerly issued to your own account, please tell us the invoice number.
> 
> Ledgerly Support

---

## 8. DV-02: Charged twice?

> I see two $480 lines on our card statement for this month. Please refund one.

Requester role: billing_admin. Proposed action: none.

<details><summary>Passages the drafter was given</summary>

**POL-004§1** Duplicate charge handling: 1. Definition: A **duplicate charge** is two or more **succeeded** charges to the same merchant for the **same invoice**, or for the same plan and the same billing period, within **72 hours** of each other.

**POL-004§3** Duplicate charge handling: 3. Remedy: Refund the **later** of the duplicate charges, in full, to the original payment method. Do not offer a credit instead unless the merchant asks for one.

**POL-004§2** Duplicate charge handling: 2. Verify before proposing a refund: Check every item. If any check fails, it is not a duplicate under this policy.

1. **Both charges succeeded.** A `pending` card authorization or a `processing` ACH payment is not a charge yet. Pending authorizations that do not settle drop off the merchant's statement within 5 to 7 business days. Tell the merchant this instead of refunding.
2. **Same invoice or same period.** An upgrade invoice and a renewal invoice in the same week are two different invoices, not a duplicate. So are charges for two separate subscriptions.
3. **No refund already issued.** Check the charge's refunds list. If a refund exists, tell the merchant when it was issued.
4. **Not a retried failed payment.** A failed attempt followed by a successful retry is one charge, not two.

**POL-004§4** Duplicate charge handling: 4. Window: Duplicate charges are refundable for up to **180 days** from the charge date. This overrides the 60-day general window in POL-001 section 3.

**POL-004§6** Duplicate charge handling: 6. Customer message: Confirm the two charges by date, amount and last four digits of the card, say a refund of the second charge has been submitted for approval, and say that refunds appear within 5 to 10 business days. Do not promise the refund before it is approved.

</details>

**Draft X**

> Hi,
> 
> Thanks for flagging the two $480 lines on your card statement this month. Could you send us the invoice number these two charges relate to, along with their dates and the last four digits of the card?
> 
> Ledgerly Support

**Draft Y**

> Hi, Thanks for flagging the two $480 lines on your card statement this month. Before we can look at a refund, we need to confirm that both lines are settled charges for the same invoice. If one of the lines is a pending card authorization, it isn't a charge yet and it may drop off your statement within 5 to 7 business days. Could you send the invoice number, the date of each charge, and the last four digits of the card used? Once we have those, we'll check the charges and reply here.
> 
> Ledgerly Support

---

## 9. DV-03: Double billed after card failure

> Our card failed on the 1st and then you charged us on the 3rd. That's two charges, refund one please.

Requester role: owner. Proposed action: none.

<details><summary>Passages the drafter was given</summary>

**POL-004§1** Duplicate charge handling: 1. Definition: A **duplicate charge** is two or more **succeeded** charges to the same merchant for the **same invoice**, or for the same plan and the same billing period, within **72 hours** of each other.

**POL-004§2** Duplicate charge handling: 2. Verify before proposing a refund: Check every item. If any check fails, it is not a duplicate under this policy.

1. **Both charges succeeded.** A `pending` card authorization or a `processing` ACH payment is not a charge yet. Pending authorizations that do not settle drop off the merchant's statement within 5 to 7 business days. Tell the merchant this instead of refunding.
2. **Same invoice or same period.** An upgrade invoice and a renewal invoice in the same week are two different invoices, not a duplicate. So are charges for two separate subscriptions.
3. **No refund already issued.** Check the charge's refunds list. If a refund exists, tell the merchant when it was issued.
4. **Not a retried failed payment.** A failed attempt followed by a successful retry is one charge, not two.

**POL-004§3** Duplicate charge handling: 3. Remedy: Refund the **later** of the duplicate charges, in full, to the original payment method. Do not offer a credit instead unless the merchant asks for one.

**POL-001§3** Refund policy (Ledgerly account fees): 3. Refund window: - Charges are refundable to the original payment method within **60 days** of the charge date.
- After 60 days, the remedy is an **account credit** only.
- **Exceptions:** duplicate charges (POL-004) and charges caused by a Ledgerly billing error are refundable for up to **180 days**.

**RB-003§4** Billing dispute workflow: 4. Chargebacks: If the merchant has already filed a chargeback with their bank (`charge.dispute.created`), do **not** also issue a refund; that would pay twice. Route to Billing Operations.

</details>

**Draft X**

> Hi, Thanks for writing in about the charge on the 3rd after your card failed on the 1st. A failed payment followed by a successful retry counts as one charge, not two, so this would not be treated as a duplicate charge under our policy. Could you send the invoice number and the amount of each charge you see on your statement so we can check them?
> 
> Ledgerly Support

**Draft Y**

> Hi,
> 
> Thanks for writing about the card failure on the 1st and the charge on the 3rd. A failed attempt followed by a successful retry counts as one charge, not two, so it is not treated as a duplicate charge. A failed attempt is not a charge, so only the successful one should be on your statement. If you can see two successful charges for the same invoice, send us the invoice number and both charge dates so we can take a closer look.
> 
> Ledgerly Support

---

## 10. DV-05: Charged after immediate cancellation - want money back

> We cancelled immediately on Nov 10 and closed everything. You charged our plan fee of $480 on Dec 1. We want the money back on our card, we're not coming back.

Requester role: owner. Proposed action: refund (PENDING approval).

<details><summary>Passages the drafter was given</summary>

**POL-005§3** Charges after cancellation: 3. Charges that need a remedy: - A renewal charge where the cancellation was submitted **at least 24 hours before** renewal. This is a Ledgerly billing error.
- A renewal charge where the cancellation was submitted **less than 24 hours before** renewal and the renewal invoice had already finalized. This is not an error, but Ledgerly remedies it once per account as goodwill.
- Any plan fee charged after an immediate cancellation.

**POL-005§5** Charges after cancellation: 5. When to refund instead: Refund to the original payment method instead of crediting only if **both** are true:
- the merchant explicitly asks for money back, **and**
- the merchant has **no** other active Ledgerly subscriptions (the account is fully closed).

The refund window in POL-001 applies (180 days for billing errors, 60 days for goodwill cases).

**POL-005§1** Charges after cancellation: 1. First, find what kind of cancellation it was: Look at the account's cancellation record: `cancel_at_period_end` (end of term) or `canceled_immediately`, and the timestamp it was submitted.

**POL-005§2** Charges after cancellation: 2. Expected charges (no remedy): These are legitimate and should be explained, not reversed:

- **Arrears billing:** usage and platform fees for the final period, billed up to **35 days** after the term ends (HC-008 section 2).
- A plan fee for a term that started **before** the cancellation was submitted.

**HC-008§3** Cancel your Ledgerly subscription: 3. Cancel immediately: Choose **Immediately** to end access today.
- Monthly plans: no refund for the rest of the month.
- Annual plans: see the refund rules in your Ledgerly agreement. In most cases the annual fee is refundable only within 14 days of the annual charge.

</details>

**Draft X**

> Hi, Thanks for explaining that you cancelled immediately on November 10 and want the $480 plan fee charged on December 1 returned to your card. A plan fee charged after an immediate cancellation is one of the charges we look at for a remedy. Because you have asked for money back and your account is fully closed, the refund goes to the original payment method rather than a credit. I've sent a refund of $480.00 on invoice INV-D0501 to our billing team for review, and we'll confirm here once it's approved.
> 
> Ledgerly Support

**Draft Y**

> Hi,
> 
> Thanks for writing about the $480 plan fee charged on Dec 1 after your immediate cancellation on Nov 10. A plan fee charged after an immediate cancellation is a charge that needs a remedy. I've sent a refund of $480.00 on invoice INV-D0501 to our billing team for review, and we'll confirm here once it's approved.
> 
> Ledgerly Support

---
