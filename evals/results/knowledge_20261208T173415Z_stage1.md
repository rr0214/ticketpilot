# Knowledge agent eval 20261208T173415Z_stage1

Embedder `wordllama-l2_supercat-256`, reranker `none` prompt `-`, datasets golden_v1 (n=50) + knowledge dev set (n=22), git `60ba0da`. Category/language from `latest triage run`. Ablation: {'pins': True, 'translate': True}.

## Each stage, measured separately (golden_v1 rows with citation labels)

| Stage | recall@5 | hit@5 | MRR | recall@20 (reranker pool) |
|---|---|---|---|---|
| keyword | 47% | 62% | 0.46 | 78% |
| vector | 50% | 75% | 0.59 | 74% |
| hybrid | 56% | 81% | 0.56 | 82% |

Superseded doc (POL-002) in top 5: 13/72 queries without the status filter (GS-013, GS-021, GS-024, GS-025, GS-028, GS-031, GS-032, DV-U2, DV-T1, DV-T2, DV-T3, DV-T5, DV-T26), 0/72 with it.

