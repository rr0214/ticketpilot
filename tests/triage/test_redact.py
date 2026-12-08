from shared.redact import redact


def test_redacts_gs032_style_pii():
    t = ("Hi, I'm Jordan Lee, card 4242 4242 4242 4242 exp 09/28, SSN 123-45-6789 for verification. "
         "We were charged $150 twice on INV-20555. Call me at (415) 555-0142 or jordan@acme.example.")
    out = redact(t)
    for secret in ("4242 4242", "09/28", "123-45-6789", "555-0142", "jordan@acme.example"):
        assert secret not in out
    assert "INV-20555" in out and "$150" in out  # business identifiers survive


def test_non_luhn_long_numbers_are_kept():
    assert redact("order 1234567890123") == "order 1234567890123"


def test_json_escaped_text():
    import json
    assert "4242" not in redact(json.dumps({"body": "card 4242-4242-4242-4242"}))
