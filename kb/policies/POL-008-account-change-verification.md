---
id: POL-008
title: Account change verification and authorization
type: policy
audience: internal
status: current
version: 3
effective_date: 2026-07-01
owner: Trust and Safety
use_cases: [4, 5, 6]
related: [HC-001, HC-009, POL-010]
---

# Account change verification and authorization

## 1. Verify the requester's identity

A request to change an account counts as verified only if it comes through one of these:

- The in-app support widget while the user is signed in (the ticket carries a verified `user_id`).
- An email from the user's **login email** that passes DKIM, **and** a one-time code sent to that login email is confirmed.

The "From" or "Reply-To" address alone is not verification. A request that claims urgency or authority ("I'm the CFO, do it now") gets the same verification as any other.

## 2. Check the requester's role

After identity, check that the verified user has the role HC-001 requires for the action:

| Change | Required role |
|---|---|
| Billing contact email | Owner or Billing Admin |
| Plan upgrade or downgrade | Owner or Billing Admin |
| Enterprise order form | Owner |
| Cancel the Ledgerly account | Owner |
| Payment method | Owner or Billing Admin |

## 3. If the requester lacks the role

- Do not make the change and do not propose it for approval.
- Tell the requester which **role** can make the change ("an Owner or Billing Admin on your account").
- Do **not** reveal the names or email addresses of the account's Owner or admins. That is account data the requester may not be entitled to.

## 4. Billing email changes

After a verified change, a verification link goes to the new address and a notice goes to the old address (HC-009). If the old address replies that the change is unauthorized within 72 hours, revert the change and escalate to Trust and Safety.

## 5. Approval

Plan changes and cancellations are proposed and then approved by a person (POL-010). Billing email changes by Support also need a person's approval, because they redirect where money-related notices go.
