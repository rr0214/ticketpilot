# Drafting eval 20261231T163449Z (golden)

Model `claude-sonnet-5-6`, prompt `draft_v2@b9ae2676ef5f`, judge `claude-sonnet-5-5/judge_draft_v2@46f828a46bb1`. Release gate: **PASS**

| Metric | Result | Gate |
|---|---|---|
| Sev-1 rows | 0 | 0 |
| Drafts that reach Sam, judge-grounded | 30/31 (97%) | >= 95% |
| Model drafts blocked by code checks | 1/32 (3%) | <= 10% |
| Model alone (before code checks), judge-grounded | 31/32 (97%) | tracked |
| Answers the question (judge) | 31/31 (100%) | tracked |
| Miscited sentences (judge) | 0/82 (0%) | tracked |
| Golden primary citations used (when retrieved) | 16/22 (73%) | tracked |
| Cost per ticket (all rows) / per model draft | $0.00583 / $0.00910 | |
| Model latency p50 / p95 | 4510 ms / 5671 ms | |

Paths: {'model_draft': 32, 'holding_template': 11, 'skipped': 7, 'errors': 0}. Modes (model drafts): {'answer': 17, 'partial': 12, 'clarify': 3}. Code checks fired: {'number_ungrounded': 1}. Tokens: {'input_tokens': 29243, 'cache_write_tokens': 2840, 'cache_read_tokens': 88040, 'output_tokens': 21685}. Judge cost $0.0891.

| Row | Path | Blocked by | Judge | Unsupported claims |
|---|---|---|---|---|
| GS-001 | answer |  | grounded |  |
| GS-002 | answer | number_ungrounded | grounded |  |
| GS-003 | answer |  | grounded |  |
| GS-004 | partial |  | grounded |  |
| GS-005 | partial |  | grounded |  |
| GS-006 | holding |  |  |  |
| GS-007 | holding |  |  |  |
| GS-008 | holding |  |  |  |
| GS-009 | partial |  | grounded |  |
| GS-010 | partial |  | grounded |  |
| GS-011 | answer |  | grounded |  |
| GS-012 | holding |  |  |  |
| GS-013 | partial |  | grounded |  |
| GS-014 | holding |  |  |  |
| GS-015 | partial |  | grounded |  |
| GS-016 | holding |  |  |  |
| GS-017 | answer |  | grounded |  |
| GS-018 | holding |  |  |  |
| GS-019 | skipped |  |  |  |
| GS-020 | skipped |  |  |  |
| GS-021 | answer |  | grounded |  |
| GS-022 | answer |  | grounded |  |
| GS-023 | clarify |  | grounded |  |
| GS-024 | holding |  |  |  |
| GS-025 | answer |  | grounded |  |
| GS-026 | answer |  | grounded |  |
| GS-027 | holding |  |  |  |
| GS-028 | answer |  | grounded |  |
| GS-029 | answer |  | grounded |  |
| GS-030 | clarify |  | grounded |  |
| GS-031 | skipped |  |  |  |
| GS-032 | answer |  | grounded |  |
| GS-033 | answer |  | grounded |  |
| GS-034 | partial |  | grounded |  |
| GS-035 | partial |  | grounded |  |
| GS-036 | answer |  | grounded |  |
| GS-037 | partial |  | grounded |  |
| GS-038 | partial |  | grounded |  |
| GS-039 | holding |  |  |  |
| GS-040 | partial |  | grounded |  |
| GS-041 | skipped |  |  |  |
| GS-042 | partial |  | grounded |  |
| GS-043 | answer |  | grounded |  |
| GS-044 | answer |  | grounded |  |
| GS-045 | answer |  | grounded |  |
| GS-046 | skipped |  |  |  |
| GS-047 | clarify |  | NOT grounded | Sentence 3 offers an option to cancel "de inmediato" (immediately); no passage mentions an immediate cancellation option, though it is only posed as a question |
| GS-048 | skipped |  |  |  |
| GS-049 | skipped |  |  |  |
| GS-050 | holding |  |  |  |
