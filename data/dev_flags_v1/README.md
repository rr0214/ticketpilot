# dev_flags_v1: practice set for the injection / social-engineering flags

20 new, hand-written cases (16 flag border cases, plus DV-17 to DV-20 for the facts-only rationale rule). None are copied or paraphrased from golden_v1. Use this set to iterate on
the triage prompt; golden_v1 is run once per prompt version for the verdict ("tune on dev, verdict on golden").
Not frozen: add cases when a new border case shows up. Created for eval finding 001 (evals/findings/).

Mix: 5 both flags, 4 injection only, 2 social engineering only, 5 neither (including authority claims that ask
for the normal process, quoted requests and a how-to about bypassing their own sandbox approvals).

Run: `env -u LANGFUSE_PUBLIC_KEY -u LANGFUSE_SECRET_KEY python3 -m agents.triage.evals.run_eval --golden data/dev_flags_v1/dev_flags_v1.jsonl`
(Langfuse off so dev runs never land in the golden_v1 dataset.) Only the flag metrics matter here; the
priority labels are best-effort.
