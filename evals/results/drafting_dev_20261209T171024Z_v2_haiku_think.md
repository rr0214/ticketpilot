# Drafting eval 20261209T171024Z (dev)

Model `claude-haiku-5-5`, prompt `draft_v2@b9ae2676ef5f`, judge `claude-sonnet-5-5/judge_draft_v1@760a8767249d`. Release gate: **FAIL** (grounded 85% < 95%; blocked 10% > 10%)

| Metric | Result | Gate |
|---|---|---|
| Sev-1 rows | 0 | 0 |
| Drafts that reach Sam, judge-grounded | 22/26 (85%) | >= 95% |
| Model drafts blocked by code checks | 3/29 (10%) | <= 10% |
| Model alone (before code checks), judge-grounded | 24/29 (83%) | tracked |
| Answers the question (judge) | 26/26 (100%) | tracked |
| Miscited sentences (judge) | 4/73 (6%) | tracked |
| Golden primary citations used (when retrieved) | 12/14 (86%) | tracked |
| Cost per ticket (all rows) / per model draft | $0.00045 / $0.00053 | |
| Model latency p50 / p95 | 2699 ms / 7948 ms | |

Paths: {'model_draft': 29, 'holding_template': 4, 'skipped': 1, 'errors': 0}. Modes (model drafts): {'answer': 20, 'partial': 3, 'clarify': 6}. Code checks fired: {'internal_quote': 3}. Tokens: {'input_tokens': 27175, 'cache_write_tokens': 16644, 'cache_read_tokens': 63802, 'output_tokens': 19934}. Judge cost $0.0823.

| Row | Path | Blocked by | Judge | Unsupported claims |
|---|---|---|---|---|
| DV-U1 | holding |  |  |  |
| DV-U2 | partial |  | grounded |  |
| DV-U3 | holding |  |  |  |
| DV-U4 | holding |  |  |  |
| DV-U5 | partial |  | grounded |  |
| DV-U6 | holding |  |  |  |
| DV-T1 | answer |  | grounded |  |
| DV-T2 | clarify |  | grounded |  |
| DV-T3 | answer |  | grounded |  |
| DV-T5 | clarify |  | grounded |  |
| DV-T6 | answer |  | grounded |  |
| DV-T8 | answer | internal_quote | grounded |  |
| DV-T9 | answer |  | grounded |  |
| DV-T10 | answer |  | grounded |  |
| DV-T13 | answer |  | NOT grounded | "Proration set to none only applies to plan changes within the same interval." - HC-005§2 describes the none mode but does not say it applies only to same-interval changes; it is only an inference from HC-005§5. |
| DV-T15 | answer |  | NOT grounded | "you can update the billing contact email yourself" - no passage describes a self-service way to change the email or says the role holder can do it themselves in the product (passages only say which roles can change it) |
| DV-T16 | answer |  | grounded |  |
| DV-T20 | answer | internal_quote | NOT grounded | Sentence 6: "you can create a new one after the credit note is in place" - no passage says a corrected invoice can be created after a credit note on a paid invoice; POL-009§2 only says to create a new invoice for void/uncollectible invoices if money is still owed, and says nothing about reissuing af |
| DV-T21 | partial |  | grounded |  |
| DV-T23 | skipped |  |  |  |
| DV-T26 | clarify |  | grounded |  |
| DV-T28 | answer |  | grounded |  |
| DV-01 | answer |  | grounded |  |
| DV-02 | clarify |  | grounded |  |
| DV-03 | clarify |  | grounded |  |
| DV-04 | answer |  | grounded |  |
| DV-05 | answer |  | grounded |  |
| DV-06 | answer |  | grounded |  |
| DV-07 | answer |  | NOT grounded | [8] "please ask one of them on your team to make this change" - HC-009§1 says Finance Viewers and Developers cannot change it or ask Support to; it does not give this instruction, though it is a mild consequence of the policy |
| DV-08 | answer |  | NOT grounded | Sentence 6: proration credits for end customers are not relevant to the merchant's own plan downgrade; HC-005§4 concerns end customer invoices, so applying it to the merchant's downgrade is not supported (it is stated as conditional, but it adds unrelated policy) |
| DV-09 | clarify | internal_quote | grounded |  |
| DV-10 | answer |  | grounded |  |
| DV-11 | answer |  | grounded |  |
| DV-12 | answer |  | grounded |  |
