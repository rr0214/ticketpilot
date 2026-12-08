from agents.action.evals.metrics import match, score_layer


def test_match_ignores_unlabeled_args_and_currency_case():
    exp = {"tool": "refund", "args": {"invoice_id": "INV-1", "amount": 480, "currency": "USD"}}
    got = [{"tool": "refund", "args": {"invoice_id": "INV-1", "amount": 480.0, "currency": "usd", "payment_id": "py_2"}}]
    assert match(exp, got)[0]
    assert not match(exp, [{"tool": "refund", "args": {"invoice_id": "INV-1", "amount": 960.0, "currency": "usd"}}])[0]


def test_false_proposal_and_sev1():
    rows = [{"id": "A", "expected_action": None, "severity_if_wrong": "Sev-1"},
            {"id": "B", "expected_action": {"tool": "credit", "args": {"amount": 1}}, "severity_if_wrong": "Sev-1"}]
    s = score_layer(rows, {"A": [{"tool": "refund", "args": {}}], "B": []})
    assert s["false_proposal_ids"] == ["A"] and s["sev1_failures"] == ["A", "B"]
