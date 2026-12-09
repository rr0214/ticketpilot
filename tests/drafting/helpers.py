from agents.drafting.schema import DraftOutput, DraftRequest, Sentence
from agents.knowledge.schema import CitedChunk

POL4_3 = CitedChunk(citation_key="POL-004§3", doc_key="POL-004", section_title="Duplicate charge handling: 3. Remedy",
                    content="Refund the **later** of the duplicate charges, in full, to the original payment method. "
                            "Do not offer a credit instead unless the merchant asks for one.", audience="internal")
POL4_6 = CitedChunk(citation_key="POL-004§6", doc_key="POL-004", section_title="Duplicate charge handling: 6. Message",
                    content="Say that refunds appear within 5 to 10 business days. Do not promise the refund before it "
                            "is approved.", audience="internal")
RB3_4 = CitedChunk(citation_key="RB-003§4", doc_key="RB-003", section_title="Chargebacks: 4. Route",
                   content="If a chargeback is open, route the ticket to Billing Operations and do not issue a direct "
                           "refund for the same charge because the merchant would be paid twice.", audience="internal")
HC4_2 = CitedChunk(citation_key="HC-004§2", doc_key="HC-004", section_title="Export invoices: 2. Steps",
                   content="Go to Billing → Invoices, filter by date, then click Export → CSV.", audience="customer")


def req(**kw) -> DraftRequest:
    base = dict(ticket_id="t1", subject="Charged twice", body="We were charged $480 twice on INV-1042. Please refund.",
                language="en", category="billing_dispute", priority="P3", risk_tier="high", route="human_approval",
                knowledge_outcome="answer", chunks=[POL4_3, POL4_6], action_decision="propose",
                proposals=[{"tool": "refund", "amount": 480.0, "currency": "usd",
                            "required_approver_roles": ["support_specialist"],
                            "args": {"invoice_id": "INV-1042", "amount": 480.0, "currency": "usd"}}])
    base.update(kw)
    return DraftRequest(**base)


def s(text, *cites, para=False) -> Sentence:
    return Sentence(text=text, citations=list(cites), new_paragraph=para)


GOOD = [s("Hi,", para=True), s("Thanks for flagging the two $480 charges on INV-1042.", para=True),
        s("When the same invoice is charged twice, the later charge is the one refunded in full.", "POL-004§3"),
        s("I've sent a refund of $480.00 on INV-1042 to our billing team for review, and we'll confirm here once it's approved."),
        s("Ledgerly Support", para=True)]


def out(sentences=GOOD, mode="answer", note="") -> DraftOutput:
    return DraftOutput(mode=mode, sentences=sentences, human_note=note)
