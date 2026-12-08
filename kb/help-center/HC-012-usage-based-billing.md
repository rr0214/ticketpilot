---
id: HC-012
title: Usage-based (metered) billing
type: how-to
audience: customer
status: current
version: 2
effective_date: 2026-01-15
owner: Product Support
use_cases: []
related: [HC-003, HC-011]
---

# Usage-based (metered) billing

## 1. How it works

Report usage with `POST /v1/usage_records`. Ledgerly totals usage for the billing period and adds a metered line to the invoice at the end of the period (billing in arrears).

## 2. Late usage

Usage records with a timestamp in a closed period are accepted for up to **48 hours** after the period ends and are added to that period's invoice only if it is still a draft. Otherwise they are billed on the next invoice.

## 3. Coupons and usage

Coupons do not discount usage lines unless created with `applies_to_usage: true` (HC-003 section 3).
