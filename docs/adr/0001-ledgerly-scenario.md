# ADR 0001: Scenario is Ledgerly, a fictional billing platform

- Status: Accepted
- Date: 2026-12-08

## Decision
TicketPilot is built for the support team of Ledgerly, a fictional billing platform (recurring invoices, usage-based pricing, dunning, revenue reports) for about 2,000 mid-market SaaS companies. Five ticket categories: how-to and configuration (~40%), billing disputes (~25%), API and integration bugs (~20%), account changes (~10%), urgent or outage (~5%). All data is synthetic.

## Why
Billing tickets put money on the line. That makes risk tiers, human approval and groundedness matter in a way an interviewer can feel: a wrong answer is a wrong refund, not a typo.

## Alternative rejected
A generic SaaS help desk. Its tickets are low stakes, so the responsible-AI design would look decorative.

## Consequences
- The mock data (customers, invoices, payments, webhook events) and the knowledge base must be internally consistent, so planted scenarios (for example the $480 double charge and the webhook showcase) are checkable.
- Fictional company means no real customer data and no PII risk in the prototype.
