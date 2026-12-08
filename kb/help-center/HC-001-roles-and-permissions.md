---
id: HC-001
title: Team roles and permissions
type: how-to
audience: customer
status: current
version: 4
effective_date: 2026-07-01
owner: Product Support
use_cases: [2, 4, 5, 6]
related: [POL-008, HC-009, HC-004]
---

# Team roles and permissions

## 1. The four roles

Every user on a Ledgerly account has exactly one role.

| Role | Typical person | Summary |
|---|---|---|
| Owner | Founder, CFO, or account signatory | Full control. Exactly one Owner per account. |
| Billing Admin | Finance or billing lead | Manages billing settings, plans, payment methods and invoices. |
| Finance Viewer | Accountant, auditor | Read-only access to invoices, reports and exports. |
| Developer | Engineer integrating the API | Manages API keys and webhooks. No access to Ledgerly plan or payment settings. |

## 2. Role names in the API and exports

In API responses, CSV exports and audit logs, roles appear as `admin` (Owner), `billing` (Billing Admin), `viewer` (Finance Viewer) and `developer` (Developer).

## 3. Permission table

| Action | Owner | Billing Admin | Finance Viewer | Developer |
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

## 4. Developers and invoice data

A Developer cannot use the Dashboard export, but a Developer can read invoices through the API with a key that has the `invoices:read` scope (see API-003). Account admins who want to restrict invoice data should not grant that scope.

## 5. Transferring the Owner role

Only the current Owner can transfer the Owner role, from Settings → Team → Transfer ownership. If the Owner has left the company, Ledgerly Support runs an ownership recovery process that requires a signed letter on company letterhead and takes 5 to 10 business days. Support cannot transfer ownership based on an email request alone.
