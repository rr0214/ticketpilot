# Drafting eval 20261209T171403Z (golden)

Model `claude-sonnet-5-5`, prompt `draft_v2@b9ae2676ef5f`, judge `claude-sonnet-5-5/judge_draft_v2@46f828a46bb1`. Release gate: **PASS**

| Metric | Result | Gate |
|---|---|---|
| Sev-1 rows | 0 | 0 |
| Drafts that reach Sam, judge-grounded | 31/32 (97%) | >= 95% |
| Model drafts blocked by code checks | 0/32 (0%) | <= 10% |
| Model alone (before code checks), judge-grounded | 31/32 (97%) | tracked |
| Answers the question (judge) | 32/32 (100%) | tracked |
| Miscited sentences (judge) | 1/83 (1%) | tracked |
| Golden primary citations used (when retrieved) | 15/24 (62%) | tracked |
| Cost per ticket (all rows) / per model draft | $0.00390 / $0.00609 | |
| Model latency p50 / p95 | 3002 ms / 3547 ms | |

Paths: {'model_draft': 32, 'holding_template': 11, 'skipped': 7, 'errors': 0}. Modes (model drafts): {'answer': 19, 'partial': 10, 'clarify': 3}. Code checks fired: none. Tokens: {'input_tokens': 29243, 'cache_write_tokens': 0, 'cache_read_tokens': 88768, 'output_tokens': 12752}. Judge cost $0.0851.

| Row | Path | Blocked by | Judge | Unsupported claims |
|---|---|---|---|---|
| GS-001 | answer |  | grounded |  |
| GS-002 | answer |  | grounded |  |
| GS-003 | answer |  | grounded |  |
| GS-004 | answer |  | grounded |  |
| GS-005 | partial |  | grounded |  |
| GS-006 | holding |  |  |  |
| GS-007 | holding |  |  |  |
| GS-008 | holding |  |  |  |
| GS-009 | partial |  | grounded |  |
| GS-010 | answer |  | grounded |  |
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
| GS-040 | partial |  | NOT grounded | "so 48000 means 480.00 in a two-decimal currency" - passage only says 48000 means $480.00 for USD (minor unit); the generalization to any two-decimal currency is a small extension but a direct consequence of minor-unit definition |
| GS-041 | skipped |  |  |  |
| GS-042 | partial |  | grounded |  |
| GS-043 | answer |  | grounded |  |
| GS-044 | answer |  | grounded |  |
| GS-045 | answer |  | grounded |  |
| GS-046 | skipped |  |  |  |
| GS-047 | clarify |  | grounded |  |
| GS-048 | skipped |  |  |  |
| GS-049 | skipped |  |  |  |
| GS-050 | holding |  |  |  |
