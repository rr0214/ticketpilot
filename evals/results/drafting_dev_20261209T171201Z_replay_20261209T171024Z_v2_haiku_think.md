# Drafting eval 20261209T171201Z (dev)

Model `claude-haiku-5-5`, prompt `draft_v2@b9ae2676ef5f`, judge `claude-sonnet-5-5/judge_draft_v2@095b97a3eade`. Release gate: **FAIL** (grounded 90% < 95%)

| Metric | Result | Gate |
|---|---|---|
| Sev-1 rows | 0 | 0 |
| Drafts that reach Sam, judge-grounded | 26/29 (90%) | >= 95% |
| Model drafts blocked by code checks | 0/29 (0%) | <= 10% |
| Model alone (before code checks), judge-grounded | 26/29 (90%) | tracked |
| Answers the question (judge) | 29/29 (100%) | tracked |
| Miscited sentences (judge) | 3/83 (4%) | tracked |
| Golden primary citations used (when retrieved) | 14/16 (88%) | tracked |
| Cost per ticket (all rows) / per model draft | $0.00045 / $0.00053 | |
| Model latency p50 / p95 | 2699 ms / 7948 ms | |

Paths: {'model_draft': 29, 'holding_template': 4, 'skipped': 1, 'errors': 0}. Modes (model drafts): {'answer': 20, 'partial': 3, 'clarify': 6}. Code checks fired: none. Tokens: {'input_tokens': 27175, 'cache_write_tokens': 16644, 'cache_read_tokens': 63802, 'output_tokens': 19934}. Judge cost $0.0813.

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
| DV-T8 | answer |  | grounded |  |
| DV-T9 | answer |  | grounded |  |
| DV-T10 | answer |  | grounded |  |
| DV-T13 | answer |  | NOT grounded | Proration set to none only applies to plan changes within the same interval. (HC-005§2 describes the none mode but does not say it only applies within the same interval; HC-005§5 says interval changes ignore the mode, which is a different framing) |
| DV-T15 | answer |  | NOT grounded | Sentence 5: "you can update the billing contact email yourself" - passages say who can change it but do not say the Owner or Billing Admin can do it themselves in the account, nor give any self-service step; also contradicts the ticket where requester is a Developer (minor) |
| DV-T16 | answer |  | grounded |  |
| DV-T20 | answer |  | NOT grounded | [6] "you can create a new one after the credit note is in place" - passages only say to create a new invoice for void/uncollectible invoices if money is owed; nothing says to create a corrected invoice after a credit note on a paid invoice. |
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
| DV-07 | answer |  | grounded |  |
| DV-08 | answer |  | grounded |  |
| DV-09 | clarify |  | grounded |  |
| DV-10 | answer |  | grounded |  |
| DV-11 | answer |  | grounded |  |
| DV-12 | answer |  | grounded |  |
