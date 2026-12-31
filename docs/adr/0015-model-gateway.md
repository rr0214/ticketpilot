# ADR 0015: Model gateway v1, an in-process front door with an eval-gated backup model

- Status: Proposed (2026-12-31). Rebecca approved building a small gateway; Accepted once they confirm the choices below
- Builds on: ADR 0008 (right-sized models), ADR 0009 (evals as release gates), ADR 0011 (fail closed)
- Closes the open question "model gateway (OpenRouter vs direct)"

## Who needs it
Sam, on the day Haiku is down. Triage reads every ticket first, and triage runs on Haiku. Without a backup, all 50
golden tickets land in one unsorted pile, and the three outage tickets (GS-019, GS-048, GS-049) page nobody.

## Decision
1. **One front door.** Every agent calls `shared/gateway.py`. It picks the model, waits, switches, and prices the call
   at the rate of the model that answered. A test fails if an agent calls a model any other way.
2. **Switch only when the model did not answer:** timeout, connection error, 429, 5xx/529, or 404 (model retired).
   Never on a refusal, a bad request, a bad key or a weak answer. A second model must not be a way around a safety
   decision, or a way to hide our own bug.
3. **No untested backup.** `config/models.yaml` must name the eval run the backup passed. CI checks that run: passed,
   full golden set, same model, same prompt version. Change the prompt and CI fails until the backup is re-tested.
4. **Circuit breaker.** After 2 failed calls in a row the model is skipped for 60 s, then one call tests it.
5. **Evals never switch.** A Haiku score that Sonnet partly answered is a wrong number.
6. **Both down: a person takes the ticket,** exactly as before.

## Backup scores (Sonnet 5.6, golden_v1, same prompts, 2026-12-31)

| Agent | Primary | Backup result | Gate | Cost per ticket, primary to backup |
|---|---|---|---|---|
| Triage | Haiku 5.5 | priority 88% (primary 94%, bar 85%), 0 Sev-1 | PASS | $0.00015 to $0.0026 |
| Knowledge | Haiku 5.5 | recall@5 88% (primary 88%, bar 80%), unanswerables 2/2 | PASS | $0.0005 to $0.0105 |
| Action | Sonnet 5.5 | 10/10 actions, 0/40 false proposals | PASS | $0.0029 to $0.0035 |
| Drafting | Sonnet 5.5 | 30/31 drafts grounded (97%, bar 95%), 0 Sev-1 | PASS | $0.0039 to $0.0058 |
| Investigation | Haiku 5.5 | 10/12, 9/12, 9/12 (bar 80%), a Sev-1 in 2 of 3 runs | **FAIL: no backup** | not used |

Runs: `evals/results/backup/`. One run each except Investigation (3), so small gaps are noise.
Haiku itself does not hold the Investigation gate on repeat runs either; that is an open problem of that agent.

## Outage drill (Haiku answers 529 to every call, 50 golden tickets, real SDK retries)

| | Normal day | Haiku down, no gateway | Haiku down, with gateway |
|---|---|---|---|
| Right route | 49/50 | 4/50 | 33/50 |
| Outages that failed to page on-call | 0 | **3** | 0 |
| Refund and account proposals exactly right | 10/10 | 0/10 | 10/10 |
| Money moved without a person | 0 | 0 | 0 |
| Cost per ticket | $0.0097 | $0 (no AI) | $0.0190 (budget $0.03) |

Runs: `e2e_20261210T205912Z_investigation_v1`, `e2e_20261231T163543Z_haiku_down_control`,
`e2e_20261231T163542Z_haiku_down_failover`. The normal-day run is from 2026-12-10.

**33/50 is not a passing score (bar 95%).** The gateway makes an outage safe and useful, not invisible. The 17 misses:
- **12: Investigation has no backup,** and today a failed investigation sends the whole ticket to general human review.
- **4: Sonnet says "I don't know" where Haiku gave a partial answer** (GS-005, GS-008, GS-009, GS-013), so a person
  replies. The knowledge eval did not catch this because those four tickets have no citation label. That is a gap in
  the eval, found only by running the whole system.
- **1: GS-047,** which also misses on a normal day.

## Alternatives rejected
- **A hosted gateway (OpenRouter).** One key for many providers, but every ticket would pass through one more company,
  and our prompt caching and structured outputs would depend on how it forwards them. Not worth it for one provider.
- **A self-hosted proxy (LiteLLM).** Right when many teams share models and need quotas and keys per team. For one app
  it is another service to run, and to have go down.
- **A cheaper backup (Haiku for the Sonnet agents).** Haiku already failed those gates (ADR 0008 bake-offs).

## Tradeoffs
- **Cost:** a Haiku outage doubles cost per ticket. Prompt caches belong to one model, so the backup starts cold.
- **Latency:** the first calls wait for one retry; after that the breaker skips the dead model.
- **Less patience:** with a backup waiting, a model gets 1 retry and 30 s per try, not 3 retries and 10 minutes. A
  short rate limit can now move a call to Sonnet at a higher price.
- **One more part that can fail:** kept small, in-process, no extra network hop.
- **Same provider:** Haiku and Sonnet are both Anthropic. This covers one model failing, not the whole provider.

## Not built
Quotas, spend caps, response caching, a second provider. Breaker state lives in each process.

## Revisit trigger
- A second app or team needs models: move to a shared proxy.
- A provider-wide outage costs more than running a second provider's prompts and evals.
- Investigation gets a backup that passes. Then keep each ticket's loop on one model: the gateway chooses per call.
