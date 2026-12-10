"""The headline guarantee: kill the executor mid-run, resume it, and the ledger shows the $480 refund ONCE.

The executor runs as a real subprocess and SIGKILLs itself (kill -9: no cleanup code runs) at a chosen point.
"""
import os
import signal
import subprocess
import sys

from executor import Executor
from executor.ledgerly import LedgerlyPayments

from .conftest import ROOT
from .helpers import DOUBLE_CHARGE, approved_refund, refunds_for, steps

CHARGE = DOUBLE_CHARGE["charge"]


def run_executor(db_url, *args):
    env = {**os.environ, "DATABASE_URL": db_url, "PYTHONPATH": str(ROOT)}
    return subprocess.run([sys.executable, "-m", "executor", *args], cwd=ROOT, env=env, capture_output=True,
                          text=True, timeout=60)


def expire_lease(conn, aid):
    """Stand-in for waiting out the 60 s lease of the dead worker."""
    conn.execute("update action_executions set lease_until = now() - interval '1 second' where proposed_action_id=%s",
                 (aid,))


def test_kill_after_payment_then_resume_pays_once(conn, db_url):
    aid = approved_refund(conn)
    # Run 1: Ledgerly refunds $480, then the worker is killed before it can record that.
    crashed = run_executor(db_url, "--crash-at", "after_provider_call")
    assert crashed.returncode == -signal.SIGKILL, crashed.stderr
    [(refund_id, cents, key)] = refunds_for(conn, CHARGE)
    assert cents == 48000
    # The money moved but our records do not know yet: this is the dangerous window.
    assert conn.execute("select status from proposed_actions where id=%s", (aid,)).fetchone()[0] == "approved"
    assert conn.execute("select status, attempts from action_executions where proposed_action_id=%s",
                        (aid,)).fetchone() == ("in_progress", 1)
    # A live lease protects the action from a second worker while the first might still be running.
    assert run_executor(db_url).stdout.strip() == ""
    # Run 2, after the lease expires: same key -> Ledgerly returns the SAME refund, nothing new is paid.
    expire_lease(conn, aid)
    resumed = run_executor(db_url)
    assert resumed.returncode == 0, resumed.stderr
    assert '"status": "executed"' in resumed.stdout and '"replayed": true' in resumed.stdout
    assert refunds_for(conn, CHARGE) == [(refund_id, 48000, key)]          # still exactly one refund
    ex = conn.execute("""select status, attempts, provider_ref, replayed from action_executions
                         where proposed_action_id=%s""", (aid,)).fetchone()
    assert ex == ("succeeded", 2, refund_id, True)
    assert conn.execute("select status from proposed_actions where id=%s", (aid,)).fetchone()[0] == "executed"
    # The trail tells the whole story: approve, start #1 (no finish), start #2 (resumed), executed.
    assert [s[0] for s in steps(conn, aid)] == ["approve", "execute_start", "execute_start", "execute"]
    # And running again does nothing at all.
    assert run_executor(db_url).stdout.strip() == ""
    assert len(refunds_for(conn, CHARGE)) == 1


def test_kill_before_payment_then_resume_pays_once(conn, db_url):
    aid = approved_refund(conn)
    crashed = run_executor(db_url, "--crash-at", "after_claim")
    assert crashed.returncode == -signal.SIGKILL
    assert refunds_for(conn, CHARGE) == []                                  # nothing paid yet
    expire_lease(conn, aid)
    assert run_executor(db_url).returncode == 0
    [(_, cents, _)] = refunds_for(conn, CHARGE)
    assert cents == 48000
    assert conn.execute("select replayed, attempts from action_executions where proposed_action_id=%s",
                        (aid,)).fetchone() == (False, 2)


def test_control_without_the_key_a_retry_double_pays(conn, db_url):
    """Why the key matters. A partial refund ($100 of the $480 charge) retried with a fresh key every time: two
    refunds. With the executor's stable key the retry is a replay. (For a full refund the refundable-balance
    check would stop the second one, but then the action is wrongly marked failed after money moved.)"""
    led = LedgerlyPayments(db_url)
    args = dict(charge_id=CHARGE, amount_cents=10000, currency="usd", customer_id="cus_0007")
    led.refund(idempotency_key="naive-try-1", **args)
    led.refund(idempotency_key="naive-try-2", **args)
    assert len(refunds_for(conn, CHARGE)) == 2                              # $200 out for a $100 decision
    first = led.refund(idempotency_key="stable-key", **args)
    again = led.refund(idempotency_key="stable-key", **args)
    assert again.id == first.id and again.replayed and len(refunds_for(conn, CHARGE)) == 3


def test_two_workers_never_both_pay(conn, db_url):
    """Two executors racing on the same approved action: row lock + lease mean only one claims it."""
    aid = approved_refund(conn)
    procs = [subprocess.Popen([sys.executable, "-m", "executor"], cwd=ROOT, stdout=subprocess.PIPE, text=True,
                              env={**os.environ, "DATABASE_URL": db_url, "PYTHONPATH": str(ROOT)}) for _ in range(4)]
    outs = [p.communicate(timeout=60)[0] for p in procs]
    assert sum('"status": "executed"' in o for o in outs) == 1
    assert len(refunds_for(conn, CHARGE)) == 1
    assert conn.execute("select attempts from action_executions where proposed_action_id=%s", (aid,)).fetchone()[0] == 1


def test_in_process_run_records_everything(conn, db_url):
    aid = approved_refund(conn)
    [o] = Executor(conn, provider=LedgerlyPayments(db_url)).run_once()
    assert (o.status, o.detail["amount_cents"], o.detail["replayed"]) == ("executed", 48000, False)
    audit = conn.execute("""select detail from audit_log where proposed_action_id=%s and step='execute'""",
                         (aid,)).fetchone()[0]
    assert audit["provider_ref"] == o.detail["provider_ref"] and audit["charge_id"] == CHARGE
