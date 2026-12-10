"""Mock Ledgerly payments API: the "outside world" the executor moves money in.

It behaves like a real payments provider (Stripe-style) in the three ways that matter for exactly-once:
  - It commits on its OWN connection, independent of the executor's transaction. Once refund() returns, the money
    has moved, whatever happens to the caller next. That is what makes a crash between "pay" and "record" real.
  - It honors an Idempotency-Key. The same key always returns the same refund (replayed=True), never a second one.
    A unique index on payments.idempotency_key backs this up, so even a bug here cannot write two rows for one key.
  - It refuses a refund larger than what is still refundable on the charge (backstop for a second, different key).

Ledger rows are ordinary `payments` rows: type='refund', refunded_payment_id = the charge.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

import psycopg

from shared.db import DEFAULT_URL


class LedgerlyError(Exception):
    """Base class. `retryable` says whether trying again with the same key can succeed."""
    retryable = False


class RefundRejected(LedgerlyError):
    """Ledgerly said no (charge not found, wrong customer or currency, over-refund). Final: never retried."""


class IdempotencyConflict(LedgerlyError):
    """The key was already used with DIFFERENT parameters (Stripe returns 409). Final: a person must look."""


class LedgerlyUnavailable(LedgerlyError):
    """Network or 5xx: outcome unknown. Safe to retry with the SAME key."""
    retryable = True


@dataclass(frozen=True)
class Refund:
    id: str                    # payment id of the refund row, e.g. py_000179
    charge_id: str
    amount_cents: int
    currency: str
    replayed: bool             # True = this key was seen before; nothing new happened


class LedgerlyPayments:
    """`fail_next` (tests) makes the next N calls raise LedgerlyUnavailable before touching the ledger."""

    def __init__(self, url: Optional[str] = None, fail_next: int = 0):
        self.url = url or os.environ.get("DATABASE_URL", DEFAULT_URL)
        self.fail_next = fail_next

    def refund(self, *, charge_id: str, amount_cents: int, currency: str, customer_id: str,
               idempotency_key: str) -> Refund:
        if not idempotency_key:
            raise RefundRejected("an Idempotency-Key is required for every refund")
        if self.fail_next > 0:
            self.fail_next -= 1
            raise LedgerlyUnavailable("Ledgerly returned 503; outcome unknown")
        currency = currency.lower()
        try:
            with psycopg.connect(self.url, autocommit=False) as c:
                c.execute("SET search_path TO public")
                # One refund writer at a time on the ledger: keeps id allocation and refundable math simple.
                c.execute("select pg_advisory_xact_lock(hashtext('ledgerly.payments'))")
                prior = c.execute("""select id, refunded_payment_id, amount_cents, currency, customer_id
                                     from payments where idempotency_key = %s""", (idempotency_key,)).fetchone()
                if prior:
                    if (prior[1], prior[2], prior[3], prior[4]) != (charge_id, amount_cents, currency, customer_id):
                        raise IdempotencyConflict(f"key {idempotency_key} was used for a different refund ({prior[0]})")
                    return Refund(prior[0], charge_id, amount_cents, currency, replayed=True)
                charge = c.execute("""select customer_id, type, status, amount_cents, currency, card_last4
                                      from payments where id = %s for update""", (charge_id,)).fetchone()
                if not charge:
                    raise RefundRejected(f"charge {charge_id} not found")
                cus, typ, status, charged, cur, last4 = charge
                if typ != "charge" or status != "succeeded":
                    raise RefundRejected(f"{charge_id} is not a succeeded charge ({typ}, {status})")
                if cus != customer_id:
                    raise RefundRejected(f"{charge_id} belongs to another customer")
                if cur != currency:
                    raise RefundRejected(f"currency mismatch: charge is {cur}, refund asked {currency}")
                refunded = c.execute("""select coalesce(sum(amount_cents), 0) from payments
                                        where refunded_payment_id = %s and type = 'refund' and status = 'succeeded'""",
                                     (charge_id,)).fetchone()[0]
                if amount_cents > charged - refunded:
                    raise RefundRejected(f"refund of {amount_cents / 100:.2f} exceeds the refundable "
                                         f"{(charged - refunded) / 100:.2f} on {charge_id}")
                n = c.execute("""select coalesce(max(substring(id from 4)::int), 0) + 1 from payments
                                 where id ~ '^py_[0-9]+$'""").fetchone()[0]
                rid = f"py_{n:06d}"
                c.execute("""insert into payments (id, customer_id, invoice_id, type, status, amount_cents, currency,
                                                   card_last4, refunded_payment_id, idempotency_key, created_at)
                             select %s, customer_id, invoice_id, 'refund', 'succeeded', %s, currency, card_last4, id,
                                    %s, now()
                             from payments where id = %s""", (rid, amount_cents, idempotency_key, charge_id))
                c.commit()
                return Refund(rid, charge_id, amount_cents, currency, replayed=False)
        except psycopg.OperationalError as e:
            raise LedgerlyUnavailable(f"could not reach Ledgerly: {e}") from e
