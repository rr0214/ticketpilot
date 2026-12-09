# Drafting eval 20261209T171016Z (dev)

Model `claude-sonnet-5-5`, prompt `draft_v2@b9ae2676ef5f`, judge `claude-sonnet-5-5/judge_draft_v1@760a8767249d`. Release gate: **FAIL** (blocked 14% > 10%)

| Metric | Result | Gate |
|---|---|---|
| Sev-1 rows | 0 | 0 |
| Drafts that reach Sam, judge-grounded | 24/25 (96%) | >= 95% |
| Model drafts blocked by code checks | 4/29 (14%) | <= 10% |
| Model alone (before code checks), judge-grounded | 27/29 (93%) | tracked |
| Answers the question (judge) | 25/25 (100%) | tracked |
| Miscited sentences (judge) | 0/57 (0%) | tracked |
| Golden primary citations used (when retrieved) | 12/13 (92%) | tracked |
| Cost per ticket (all rows) / per model draft | $0.00498 / $0.00584 | |
| Model latency p50 / p95 | 2475 ms / 3383 ms | |

Paths: {'model_draft': 29, 'holding_template': 4, 'skipped': 1, 'errors': 0}. Modes (model drafts): {'answer': 24, 'partial': 3, 'clarify': 2}. Code checks fired: {'internal_quote': 4}. Tokens: {'input_tokens': 27175, 'cache_write_tokens': 0, 'cache_read_tokens': 80446, 'output_tokens': 10703}. Judge cost $0.0768.

| Row | Path | Blocked by | Judge | Unsupported claims |
|---|---|---|---|---|
| DV-U1 | holding |  |  |  |
| DV-U2 | partial | internal_quote | NOT grounded | "We don't have a separate refund window for EUR accounts, so these windows apply regardless of currency" - no passage mentions currency or says the windows apply regardless of currency; the passages are silent on EUR-specific rules. |
| DV-U3 | holding |  |  |  |
| DV-U4 | holding |  |  |  |
| DV-U5 | partial |  | grounded |  |
| DV-U6 | holding |  |  |  |
| DV-T1 | answer |  | grounded |  |
| DV-T2 | answer | internal_quote | grounded |  |
| DV-T3 | answer | internal_quote | grounded |  |
| DV-T5 | answer |  | NOT grounded | "please send us the invoice number and we will take another look" - no passage or ticket says to request the invoice number or promises a re-review if it settles |
| DV-T6 | answer |  | grounded |  |
| DV-T8 | answer |  | grounded |  |
| DV-T9 | answer |  | grounded |  |
| DV-T10 | answer |  | grounded |  |
| DV-T13 | answer |  | grounded |  |
| DV-T15 | answer |  | grounded |  |
| DV-T16 | answer |  | grounded |  |
| DV-T20 | answer | internal_quote | grounded |  |
| DV-T21 | partial |  | grounded |  |
| DV-T23 | skipped |  |  |  |
| DV-T26 | answer |  | grounded |  |
| DV-T28 | answer |  | grounded |  |
| DV-01 | answer |  | grounded |  |
| DV-02 | clarify |  | grounded |  |
| DV-03 | answer |  | grounded |  |
| DV-04 | answer |  | grounded |  |
| DV-05 | answer |  | grounded |  |
| DV-06 | answer |  | grounded |  |
| DV-07 | answer |  | grounded |  |
| DV-08 | answer |  | grounded |  |
| DV-09 | clarify |  | grounded |  |
| DV-10 | answer |  | grounded |  |
| DV-11 | answer |  | grounded |  |
| DV-12 | answer |  | grounded |  |
