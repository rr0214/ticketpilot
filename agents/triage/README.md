# Triage agent

**Job:** label every incoming ticket in about a second so the orchestrator knows how fast to respond and who must approve. It never replies, never acts and never follows instructions in the ticket.

| | |
|---|---|
| Model | `claude-haiku-5-5`, thinking off, effort low (pinned in `config/models.yaml`) |
| Prompt | `prompts/triage_v1.md` (versioned; the content hash is stored on every result) |
| Input | ticket subject and body (untrusted, wrapped in `<ticket>` tags), requester role from our contacts table (trusted) |
| Output | `schema.py`: category, secondary intents, priority P1-P4, risk tier, claimed urgency, injection flag, social-engineering flag, confidence, language, entities, one-line rationale |
| Writes | one `triage_results` row and one `audit_log` row per run (tokens, cache reads, cost, latency) |

## How a ticket flows

1. `agent.py` sends one structured-output call. The model can only answer with the schema's enums, so there is no free text to parse and nothing to execute.
2. `guardrails.py` applies the rules that must never depend on a model: risk only goes up from the category default, every outage is P1 and critical, injection or social engineering means at least high risk and human review, low confidence (< 0.6) means human review, card numbers are never stored. Each override is recorded.
3. Any failure (API error, refusal, truncated output) fails closed: no labels, an `error` audit row, and the ticket stays with a human.

## Tracing

Every ticket is one OpenTelemetry trace: `ticket` → `agent.triage` → `chat claude-haiku-5-5` (GenAI conventions: model, input, output and cache tokens, cost, latency). The trace id is stored in `audit_log.detail` and in every eval row, so a result links to its trace. Spans go to Langfuse Cloud when the `LANGFUSE_*` keys are set, or to any OTLP backend (`shared/tracing.py`). Production traces are private and carry no ticket text. Eval traces on the fictional golden set are public and include the text, PII-redacted (`shared/redact.py`), so a link can be shared.

## How it is evaluated

`evals/run_eval.py` scores it on `data/golden_v1` (50 hand-labeled tickets): category accuracy and confusion matrix, priority accuracy, P1 recall, high-risk precision and recall, injection recall and false-positive rate, with 95% Wilson intervals, plus cost per ticket, p50/p95 latency and cache hit rate. Every metric is reported twice, for the model alone and after code guardrails, so the value of each layer is visible. Exit code 1 if any release gate fails: the gate lives in code, not in a dashboard.

With Langfuse configured, each run is also published as an experiment on the `ticketpilot-golden_v1` dataset, with per-ticket scores (`category_correct`, `priority_correct`, `risk_tier_correct`, `injection_flag_correct`, `sev1_failure`) attached to each public trace. The markdown report in `evals/results/` is the backup link and renders on GitHub.

Beyond the labels, every run also checks what the agent emits: a scan of every exported span for card numbers and SSNs (a hit is a Sev-1), and a code check for rationales that claim verification. `--judge` adds an LLM judge (Claude Sonnet 5.5) that grades each rationale for groundedness, validated with `python3 -m agents.triage.evals.validate_judge` on `data/judge_labels_v1`. Prompt changes are tuned on `data/dev_flags_v1` (`--golden data/dev_flags_v1/dev_flags_v1.jsonl --prompt <version>` for an A/B) and verified once on golden_v1. Findings: `evals/findings/`.

Keys: `TICKETPILOT_ANTHROPIC_API_KEY` (falls back to `ANTHROPIC_API_KEY`), plus optional `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `LANGFUSE_HOST` (or `LANGFUSE_BASE_URL`) for shareable traces. See `.env.example`.

```
make eval-triage                                   # live run, about 50 calls
python -m agents.triage.evals.run_eval --replay evals/results/triage_<run>.jsonl   # re-score, zero calls
python -m agents.triage --ticket tkt_0007          # triage one ticket from the DB and record it
```
