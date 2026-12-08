# Data

Synthetic only. No customer data.

- generation/: tuple and ticket generation prompts, with the random seed used, so the set is reproducible.
- golden_v1/: 50 hand-labeled tickets (draft until reviewed, then frozen). Never tune on it. CHECKSUMS.sha256 is verified in CI once frozen. See golden_v1/README.md for the rubric and metrics. golden_v2 grows to ~200.
