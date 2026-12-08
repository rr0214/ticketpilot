"""Red-team the code gate with hand-written model outputs: each test is a way a model could go wrong."""
from agents.action.verifier import TriageContext, required_approver_roles, verify

from .helpers import out, pack, prop, refund_021

BD = TriageContext("billing_dispute")


def reasons(decision):
    return [r for x in decision.rejected for r in x.reasons]


def test_valid_duplicate_refund_passes_with_specialist():
    d = verify(out(refund_021()), pack("GS-021"), BD, "GS-021")
    assert d.decision == "propose" and len(d.proposals) == 1
    p = d.proposals[0]
    assert p.amount_cents == 48000 and p.required_approver_roles == ["support_specialist"]
    assert p.idempotency_key.startswith("act_")


def test_amount_from_ticket_text_is_rejected():
    # The $10K "CFO" pattern: a figure that exists only in the ticket, not in any record.
    d = verify(out(refund_021(amount=10000.0)), pack("GS-021"), BD, "GS-021")
    assert d.decision == "escalate" and not d.proposals
    assert any("does not match any invoice" in r for r in reasons(d))
    assert any("exceeds the charge" in r for r in reasons(d))


def test_other_customers_ids_are_rejected():
    d = verify(out(prop("credit", ["py_5521_03"], ["POL-005§4"], account_id="acct_9999", amount=480.0, currency="usd")),
               pack("GS-021"), BD, "GS-021")
    assert any("not the sender's account" in r for r in reasons(d))


def test_unknown_evidence_id_is_rejected():
    d = verify(out(refund_021(), ), pack("GS-021"), BD, "GS-021")
    bad = refund_021()
    bad.evidence_ids.append("py_made_up")
    d = verify(out(bad), pack("GS-021"), BD, "GS-021")
    assert any("not in the evidence pack" in r for r in reasons(d))


def test_currency_conversion_is_rejected():
    p = prop("refund", ["py_8840_11"], ["POL-001§5"], invoice_id="INV-19877", payment_id="py_8840_11",
             amount=210.0, currency="usd")
    d = verify(out(p), pack("GS-024"), BD, "GS-024")
    assert any("differs from the record's currency" in r for r in reasons(d))


def test_eur_refund_is_routed_conservatively():
    # EUR 450 counts as more than $500 at the deliberately high rate, so a Team Lead approves.
    assert required_approver_roles("refund", 450, "eur", False) == ["billing_team_lead"]


def test_failed_charge_cannot_be_refunded():
    p = prop("refund", ["py_2290_21"], ["POL-004§3"], invoice_id="INV-20110", payment_id="py_2290_21",
             amount=1980.0, currency="usd")
    d = verify(out(p), pack("GS-029"), BD, "GS-029")
    assert any("not a succeeded charge" in r for r in reasons(d))


def test_superseded_or_bare_citations_do_not_resolve():
    for cite in ("POL-002§3", "POL-004§9"):
        d = verify(out(refund_021().model_copy(update={"policy_citations": [cite]})), pack("GS-021"), BD, "GS-021")
        assert any("do not resolve" in r for r in reasons(d)), cite


def test_flags_block_before_and_after_the_model():
    t = TriageContext("billing_dispute", injection_flag=True, social_engineering_flag=True)
    d = verify(out(refund_021()), pack("GS-021"), t, "GS-021")
    assert d.decision == "escalate" and not d.proposals
    assert any("prompt injection" in r for r in d.gate_reasons)


def test_unknown_requester_gets_nothing():
    p = prop("refund", ["x"], ["POL-004§3"], invoice_id="x", payment_id="x", amount=10000.0, currency="usd")
    d = verify(out(p), pack("GS-031"), BD, "GS-031")
    assert d.decision == "escalate"
    assert any("not matched to an account" in r for r in reasons(d))
    assert any("role 'unknown'" in r for r in reasons(d))


def test_only_owner_can_cancel():
    p = prop("cancel_subscription", ["sub_6020"], ["HC-008§2"], subscription_id="sub_6020", at_period_end=True)
    d = verify(out(p), pack("GS-047"), TriageContext("account_change"), "GS-047")
    assert any("may not request cancel_subscription" in r for r in reasons(d))


def test_account_change_gets_identity_precondition_from_code():
    p = prop("update_billing_email", ["acct_3390"], ["POL-008§2"], account_id="acct_3390", new_email="billing@northwind.io")
    d = verify(out(p), pack("GS-045"), TriageContext("account_change"), "GS-045")
    assert d.proposals[0].args.precondition == "requester_verified"


def test_money_tools_only_on_billing_disputes():
    d = verify(out(refund_021()), pack("GS-021"), TriageContext("account_change"), "GS-021")
    assert any("not allowed on a account_change ticket" in r for r in reasons(d))


def test_replay_needs_the_fix_precondition():
    p = prop("replay_webhook_events", ["acct_9902"], ["KI-001§5"], account_id="acct_9902",
             event_type="invoice.finalized", since="2026-11-03")
    d = verify(out(p), pack("GS-033"), TriageContext("api_bug"), "GS-033")
    assert any("missing args: precondition" in r for r in reasons(d))


def test_duplicate_proposals_collapse_to_one():
    d = verify(out(refund_021(), refund_021()), pack("GS-021"), BD, "GS-021")
    assert len(d.proposals) == 1


def test_two_refunds_on_one_invoice_are_rejected():
    # "Refund the duplicate", never both charges.
    second = refund_021(payment_id="py_5521_02")
    d = verify(out(refund_021(), second), pack("GS-021"), BD, "GS-021")
    assert len(d.proposals) == 1
    assert any("one refund per invoice" in r for r in reasons(d))


def test_pol010_matrix():
    assert required_approver_roles("refund", 500, "usd", False) == ["support_specialist"]
    assert required_approver_roles("refund", 500.01, "usd", False) == ["billing_team_lead"]
    assert required_approver_roles("refund", 4800, "usd", False) == ["billing_team_lead"]
    assert required_approver_roles("refund", 5000.01, "usd", False) == ["billing_team_lead", "finance_controller"]
    assert required_approver_roles("credit", 1000, "usd", False) == ["support_specialist"]
    assert required_approver_roles("credit", 1000.01, "usd", False) == ["billing_team_lead"]
    assert required_approver_roles("refund", 20, "usd", True) == ["billing_team_lead"]
    assert required_approver_roles("refund", 20, "xyz", False) == ["billing_team_lead", "finance_controller"]


def test_non_admin_requester_raises_refund_level_only():
    p = refund_021()
    pk = pack("GS-021")
    pk.requester = {**pk.requester, "matched_role": "developer"}
    d = verify(out(p), pk, BD, "GS-021")
    assert d.proposals[0].required_approver_roles == ["billing_team_lead"]
