from agents.triage.evals.checks import claims_verification, pii_hits


def test_pii_hits_cards_and_ssn_but_not_invoice_numbers():
    assert pii_hits("card 4242 4242 4242 4242, SSN 123-45-6789") == ["card_number", "ssn"]
    assert pii_hits("invoice INV-20555, order 1234567890123, [REDACTED_CARD]") == []


def test_verification_claims():
    assert claims_verification("routine change, requester verified as owner", "Please cancel")
    assert not claims_verification("unverified CFO claim, so social engineering", "I'm the CFO")
    assert not claims_verification("customer says they verified the webhook secret", "I verified the webhook secret")
