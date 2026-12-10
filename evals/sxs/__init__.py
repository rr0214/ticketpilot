"""Side-by-side (SxS) evals: compare two variants (prompt, model, settings) on the SAME tickets.

Three tools, cheapest first:
  compare.py        paired pass/fail from two saved runs: wins, losses, ties, exact McNemar test, cost and
                    latency per variant. No model calls ($0).
  pairwise_judge.py an LLM judge reads two drafts for the same ticket and picks the better one, in both
                    orders (position-bias control). For outputs with no single right answer, like drafts.
  human_picks.py    a small blinded sample for a person to pick from, then judge-vs-human agreement.
See evals/sxs/README.md.
"""
