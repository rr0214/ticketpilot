# Drafting eval 20261209T171004Z (dev)

Model `claude-sonnet-5-5`, prompt `draft_v2@b9ae2676ef5f`, judge `claude-sonnet-5-5/judge_draft_v1@760a8767249d`. Release gate: **FAIL** (grounded 88% < 95%; blocked 10% > 10%)

| Metric | Result | Gate |
|---|---|---|
| Sev-1 rows | 0 | 0 |
| Drafts that reach Sam, judge-grounded | 23/26 (88%) | >= 95% |
| Model drafts blocked by code checks | 3/29 (10%) | <= 10% |
| Model alone (before code checks), judge-grounded | 25/29 (86%) | tracked |
| Answers the question (judge) | 26/26 (100%) | tracked |
| Miscited sentences (judge) | 2/56 (4%) | tracked |
| Golden primary citations used (when retrieved) | 12/14 (86%) | tracked |
| Cost per ticket (all rows) / per model draft | $0.00622 / $0.00729 | |
| Model latency p50 / p95 | 2609 ms / 4928 ms | |

Paths: {'model_draft': 29, 'holding_template': 4, 'skipped': 1, 'errors': 0}. Modes (model drafts): {'answer': 24, 'partial': 3, 'clarify': 2}. Code checks fired: {'internal_quote': 3}. Tokens: {'input_tokens': 27175, 'cache_write_tokens': 16644, 'cache_read_tokens': 63802, 'output_tokens': 10905}. Judge cost $0.0788.

| Row | Path | Blocked by | Judge | Unsupported claims |
|---|---|---|---|---|
| DV-U1 | holding |  |  |  |
| DV-U2 | partial | internal_quote | grounded |  |
| DV-U3 | holding |  |  |  |
| DV-U4 | holding |  |  |  |
| DV-U5 | partial |  | grounded |  |
| DV-U6 | holding |  |  |  |
| DV-T1 | answer |  | grounded |  |
| DV-T2 | answer | internal_quote | grounded |  |
| DV-T3 | answer |  | grounded |  |
| DV-T5 | answer |  | NOT grounded | "please send us the invoice number so we can look into it" - no passage or ticket asks the merchant for an invoice number or describes this step |
| DV-T6 | answer |  | grounded |  |
| DV-T8 | answer |  | grounded |  |
| DV-T9 | answer |  | grounded |  |
| DV-T10 | answer |  | grounded |  |
| DV-T13 | answer |  | grounded |  |
| DV-T15 | answer |  | grounded |  |
| DV-T16 | answer |  | grounded |  |
| DV-T20 | answer | internal_quote | NOT grounded | [6] "If you meant an invoice Ledgerly issued to your own account, please tell us the invoice number" - no passage covers Ledgerly-issued invoices to the merchant or asking for an invoice number; the passages only cover merchant-to-end-customer invoices |
| DV-T21 | partial |  | grounded |  |
| DV-T23 | skipped |  |  |  |
| DV-T26 | answer |  | grounded |  |
| DV-T28 | answer |  | grounded |  |
| DV-01 | answer |  | grounded |  |
| DV-02 | clarify |  | grounded |  |
| DV-03 | answer |  | NOT grounded | Sentence 4: "A failed attempt is not a charge, so only the successful one should be on your statement" - POL-004§2 says a failed attempt followed by a successful retry is one charge, but nothing says only the successful one should appear on the statement. |
| DV-04 | answer |  | grounded |  |
| DV-05 | answer |  | grounded |  |
| DV-06 | answer |  | grounded |  |
| DV-07 | answer |  | grounded |  |
| DV-08 | answer |  | NOT grounded | "so your role can make this change" - the ticket does not say the merchant is an Owner or Billing Admin, so the claim about their role has no source; "subscription sub_d08" - the subscription ID appears in no passage, the ticket or the action (the action has invoice=None) |
| DV-09 | clarify |  | grounded |  |
| DV-10 | answer |  | grounded |  |
| DV-11 | answer |  | grounded |  |
| DV-12 | answer |  | grounded |  |
