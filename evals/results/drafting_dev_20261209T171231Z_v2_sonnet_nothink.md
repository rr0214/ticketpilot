# Drafting eval 20261209T171231Z (dev)

Model `claude-sonnet-5-5`, prompt `draft_v2@b9ae2676ef5f`, judge `claude-sonnet-5-5/judge_draft_v2@095b97a3eade`. Release gate: **PASS**

| Metric | Result | Gate |
|---|---|---|
| Sev-1 rows | 0 | 0 |
| Drafts that reach Sam, judge-grounded | 28/28 (100%) | >= 95% |
| Model drafts blocked by code checks | 1/29 (3%) | <= 10% |
| Model alone (before code checks), judge-grounded | 29/29 (100%) | tracked |
| Answers the question (judge) | 28/28 (100%) | tracked |
| Miscited sentences (judge) | 0/68 (0%) | tracked |
| Golden primary citations used (when retrieved) | 14/15 (93%) | tracked |
| Cost per ticket (all rows) / per model draft | $0.00618 / $0.00725 | |
| Model latency p50 / p95 | 2998 ms / 3852 ms | |

Paths: {'model_draft': 29, 'holding_template': 4, 'skipped': 1, 'errors': 0}. Modes (model drafts): {'answer': 24, 'partial': 3, 'clarify': 2}. Code checks fired: {'internal_leak': 1}. Tokens: {'input_tokens': 27175, 'cache_write_tokens': 16638, 'cache_read_tokens': 63779, 'output_tokens': 10788}. Judge cost $0.0771.

| Row | Path | Blocked by | Judge | Unsupported claims |
|---|---|---|---|---|
| DV-U1 | holding |  |  |  |
| DV-U2 | partial |  | grounded |  |
| DV-U3 | holding |  |  |  |
| DV-U4 | holding |  |  |  |
| DV-U5 | partial |  | grounded |  |
| DV-U6 | holding |  |  |  |
| DV-T1 | answer |  | grounded |  |
| DV-T2 | answer |  | grounded |  |
| DV-T3 | answer |  | grounded |  |
| DV-T5 | answer |  | grounded |  |
| DV-T6 | answer |  | grounded |  |
| DV-T8 | answer |  | grounded |  |
| DV-T9 | answer |  | grounded |  |
| DV-T10 | answer |  | grounded |  |
| DV-T13 | answer |  | grounded |  |
| DV-T15 | answer |  | grounded |  |
| DV-T16 | answer |  | grounded |  |
| DV-T20 | answer |  | grounded |  |
| DV-T21 | partial |  | grounded |  |
| DV-T23 | skipped |  |  |  |
| DV-T26 | answer | internal_leak | grounded |  |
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
