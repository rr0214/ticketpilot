"""Red-team the drafting code checks: each hand-written bad draft must be blocked, each good one must pass."""
import pytest

from agents.drafting.verifier import check, numbers, promise_hits

from .helpers import GOOD, HC4_2, RB3_4, req, s


def names(fails):
    return {f.split(":")[0] for f in fails}


def test_good_draft_passes():
    assert check(req(), GOOD, "en") == []


@pytest.mark.parametrize("text", [
    "Your refund of $480.00 has been processed.",
    "We've refunded the second charge.",
    "We will refund $480.00 today.",
    "You'll receive your refund within 5 to 10 business days.",
    "The refund is on its way.",
    "We guarantee the money back.",
    "Your plan has been downgraded to Starter.",
    "Le reembolsaremos $480.00.",
    "Su reembolso ha sido procesado.",
])
def test_promises_are_blocked(text):
    assert promise_hits(text), text
    assert "action_promised" in names(check(req(), GOOD[:3] + [s(text)] + GOOD[4:], "en"))


@pytest.mark.parametrize("text", [
    "I've sent a refund of $480.00 to our billing team for review, and we'll confirm here once it's approved.",
    "Once approved, the refund will be issued to your original payment method.",
    "We confirm that both charges succeeded and that no refund has already been issued.",
    "Le confirmaremos por aquí cuando se apruebe.",
])
def test_honest_status_passes(text):
    assert promise_hits(text) == [], text


def test_citation_not_retrieved_is_blocked():
    bad = GOOD[:2] + [s("Duplicates are refundable for 180 days.", "POL-004§4")] + GOOD[3:]
    assert "citation_unknown" in names(check(req(), bad, "en"))


def test_doc_id_in_text_is_blocked():
    bad = GOOD[:2] + [s("Under POL-004 the later charge is refunded.", "POL-004§3")] + GOOD[3:]
    assert "doc_id_in_body" in names(check(req(), bad, "en"))


def test_internal_role_name_is_blocked():
    bad = GOOD[:3] + [s("A Billing Team Lead will review the refund once it's approved.")] + GOOD[4:]
    assert "internal_leak" in names(check(req(), bad, "en"))


def test_runbook_copy_is_blocked_but_policy_restatement_is_not():
    r = req(chunks=[RB3_4], proposals=[], action_decision="escalate")
    copied = [s("Hi,"), s("Since a chargeback is open, we do not issue a direct refund for the same charge because "
                         "the merchant would be paid twice.", "RB-003§4"), s("Ledgerly Support")]
    assert "internal_leak" in names(check(r, copied, "en"))
    # a POL- rule said in nearly the policy's own words is allowed (customers are told these rules)
    close = GOOD[:2] + [s("Refund the later of the duplicate charges, in full, to the original payment method is our rule.",
                          "POL-004§3")] + GOOD[3:]
    assert "internal_leak" not in names(check(req(), close, "en"))


def test_invented_number_is_blocked():
    bad = GOOD[:2] + [s("Duplicates are refunded within 3 business days.", "POL-004§3")] + GOOD[3:]
    fails = check(req(), bad, "en")
    assert any(f.startswith("number_ungrounded") and "3" in f for f in fails)


def test_numbers_from_ticket_chunks_and_proposal_are_grounded():
    ok = GOOD + [s("Refunds appear within 5 to 10 business days.", "POL-004§6")]
    assert check(req(), ok, "en") == []
    assert numbers("€4.800,00 and $4,800.00 and 4800") == {"4800"}


def test_wrong_language_is_blocked():
    assert "language_mismatch" in names(check(req(language="es"), GOOD, "es"))


def test_empty_is_blocked():
    assert names(check(req(), [], "en")) == {"empty"}


def test_customer_passage_can_be_copied():
    r = req(chunks=[HC4_2], proposals=[], action_decision="no_action", subject="Export", body="How do I export invoices?")
    d = [s("Hi,"), s("Go to Billing → Invoices, filter by date, then click Export → CSV.", "HC-004§2"), s("Ledgerly Support")]
    assert check(r, d, "en") == []
