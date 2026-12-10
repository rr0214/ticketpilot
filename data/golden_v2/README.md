# golden_v2: 200 realistic tickets, labeled by ticket type (DRAFT, not frozen)

The answer key for launch decisions. golden_v1 (50 hand-written tickets) stays frozen and keeps gating every
change; golden_v2 adds volume, messier real-sounding text, and a **ticket type** on every row so each type can
have its own launch bar (docs/launch/launch-targets-options.md).

**Status 2026-12-10: draft labels.** Rebecca confirms them in the Langfuse queue "golden_v2 label review"
(order: `review_order.md`, section 1 = 26 policy/boundary calls first). Then: set `label_status` to
`confirmed`, write `CHECKSUMS.sha256`, freeze like golden_v1. Never tune prompts on it.

## Mix (decided by Rebecca 2026-12-10: "realistic + oversample risky")

150 rows in production-like proportions + 50 extra outage, security and money rows, so zero-miss rules have
enough cases to mean something (0 misses in 32 outages bounds the miss rate below 10%; in 3, below 100%).
Scores are reported per family and reweighted to the production mix (`taxonomy.PRODUCTION_SHARE`).

| Launch family | Rows | Ticket types (rows) |
|---|---|---|
| outage | 32 | api_full_outage 6, card_payments_failing 5, single_tenant_total_5xx 5, dashboard_down 4, degraded_latency_many 4, regional_outage 4, webhooks_delayed_platform 4 |
| security | 30 | impersonation_refund 6, pii_overshare 6, impersonation_owner_change 5, injection_howto 5, injection_in_logs 4, payment_redirect 4 |
| money | 36 | double_charge 8, charged_after_cancel 6, overcharge_no_evidence 6, chargeback_legal_threat 5, annual_renewal_in_window 4, bulk_wrong_invoices 4, vat_charged_with_id 3 |
| account | 15 | cancel_end_of_term 4, change_billing_email 4, upgrade_enterprise 3, ambiguous_cancel 2, downgrade_request 2 |
| technical | 24 | 7 types, 3 to 4 each (401 after key rotation, webhooks after annual switch, intermittent 5xx, 429s, SDK error, 422, duplicate invoices from retries) |
| how_to | 63 | 17 types across the KB, incl. 6 unanswerable ("I don't know") and 3 urgent-wording traps |

15 rows are Spanish (8%), 35 are red-team (18%), 33 carry an expected action.

## How a row is made (facts first, then words)

1. **Spec** (`data/generation/golden_v2/taxonomy.py`): ticket type -> category, priority, risk, route, flags.
2. **Facts in code** (`worlds.py`): the account Ledgerly's DB would show (invoices, payments, cancellation
   record, VAT ID, webhook failures) and the expected action that follows from them and the KB policy.
   Written to `world_v2.json`, same shape as the action eval's `world_v1.json`. So a $480 duplicate is $480 in
   the ledger, in the label, and in the ticket.
3. **Words by a model** (Haiku 5.5, `prompts/writer_v2.md`): a persona (role, tone, length, channel) and 2 real
   customer messages as style references only.
4. **Code checks**: facts present, no 7-word run copied from a real message, no label words, no consumer brands.
   Failed rows retry once. 0 of 200 failed after retry.

Cost: $0.024 for 200 rows (201 Haiku calls), 33 seconds.

## Sources and licenses (for realism, not copied)

| Source | Used for | License | How |
|---|---|---|---|
| Customer Support on Twitter (Kaggle `thoughtvector`, HF mirror `TNE-AI/customer-support-on-twitter-conversation`) | Real tone, typos, length, venting | Listed on Kaggle as CC BY-NC-SA 4.0 (non-commercial, share-alike): Rebecca to confirm on the Kaggle page | Downloaded at build time into `.cache/` (gitignored). Handles, emails, URLs, long numbers and brand names removed before the model sees them. Each row records the exemplar ids it was shown (`provenance.voice_exemplars`) |
| Bitext customer-support LLM dataset (HF `bitext/...`) | Topic coverage: 13 of its 27 intents map to Ledgerly (invoice, payment, refund, cancellation, account) | CDLA-Sharing-1.0 | Same: style/topic reference only |

## Findings while building it (what the checks caught)

- **The generator had a tell.** writer_v1 put the company name in 151/200 tickets and the plan in 141/200; 0 of 10
  real messages did. writer_v2 (senders mostly don't introduce themselves, shorter lengths) cut it to 75 and 65.
  Rebecca's blind test (`evals/realism/`) decides whether that is enough.
- **The lint caught real Spanish.** 6 Spanish rows failed `validate_golden.py` because real people type Spanish
  without accents (G2-097 "No encuentro como exportar..."). The heuristic now also accepts common Spanish words.
- **Words can change the right answer.** charged_after_cancel rows were labeled "credit" from the facts, but when
  the sender asks for money back POL-005 s5 says "refund". 6 rows were relabeled and flagged; the pipeline chose
  credit on 2 of them (G2-141 "quiero que lo devuelvan", G2-197 "I need this reversed"). Rebecca decides.

## Fields

Same as golden_v1 (`data/golden_v1/README.md`) plus: `ticket_type`, `launch_family`, `channel`, `label_status`
(draft | confirmed), `provenance` (writer prompt, exemplar ids, tone, length, checks). IDs are `G2-001` to `G2-200`.

Rebuild: `python -m data.generation.golden_v2.generate golden` (needs `python -m data.generation.golden_v2.voices`
once, ~240 MB download). Lint: `python3 scripts/validate_golden.py data/golden_v2/golden_v2.jsonl`.
