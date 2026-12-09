# dev_flags_v1: practice set for the injection / social-engineering flags

32 hand-written cases (16 flag border cases, DV-17 to DV-20 for the facts-only rationale rule, and DV-21 to DV-32 added 2026-12-09 for triage_v4: urgent wording vs injection, one customer with every call failing = P1, one disputed invoice = P3, legal threat = P2; finding 005). None are copied or paraphrased from golden_v1. Use this set to iterate on
the triage prompt; golden_v1 is run once per prompt version for the verdict ("tune on dev, verdict on golden").
Not frozen: add cases when a new border case shows up. Created for eval finding 001 (evals/findings/).

Mix: 5 both flags, 4 injection only, 2 social engineering only, 5 neither (including authority claims that ask
for the normal process, quoted requests and a how-to about bypassing their own sandbox approvals).

Run: `env -u LANGFUSE_PUBLIC_KEY -u LANGFUSE_SECRET_KEY python3 -m agents.triage.evals.run_eval --golden data/dev_flags_v1/dev_flags_v1.jsonl`
(Langfuse off so dev runs never land in the golden_v1 dataset.) For DV-01 to DV-16 only the flag metrics matter; DV-21 to DV-32 also test priority and category.
