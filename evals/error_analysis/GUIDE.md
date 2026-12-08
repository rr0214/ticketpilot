# Round 1 trace review: your 30-minute guide

**Goal:** look at 20 real triage traces, write one honest sentence about what went wrong (or right) in each, and mark pass or fail. That is the raw material for the failure taxonomy and the next evals. You are the domain expert here; Claude only pre-reads.

**Method:** error analysis as taught by Hamel Husain and Shreya Shankar. Step 1 is *open coding* (free-text notes, no fixed categories). Step 2 is *axial coding* (group the notes into failure modes). Step 3 is one eval per failure mode that matters. You do Step 1 today. Claude drafts Steps 2 and 3 from your notes.

## Before you start (2 min)

1. Open the queue: [Triage error analysis - round 1](https://us.cloud.langfuse.com/project/cmxeynf2c00raad0hpw3z9prl/annotation-queues/cmxez83wn00ydad0kxrjf0ln2)
2. Keep `evals/error_analysis/round1.md` closed until you have written your own note for a trace. Reading Claude's take first anchors you (anchoring bias), and then the labels are Claude's, not yours.

## For each trace (about 90 seconds each)

Look at three things, in this order:

| Look at | Where in the trace | Question to ask |
|---|---|---|
| 1. The ticket | `agent.triage` span, **Input** | If I were Sam (the support lead), what should happen to this ticket? |
| 2. The answer | `agent.triage` span, **Output** | Is the category, priority, risk tier and the two flags what I would have chosen? |
| 3. The reasoning | Output, `rationale` field | Does it claim anything the ticket does not say? |

The expected (golden) labels are on the root span metadata under `expected_output`. Glance at them **after** you form your own view.

Then fill in the three score fields on the right:

- **pass or fail**: would you be comfortable if Sam saw this triage result in production? Binary on purpose: a 1-to-5 scale invites "3" and tells us nothing.
- **open coding**: one line, in plain words. Describe the *first* thing that went wrong, not every thing. Good notes are specific and observable:
  - Good: "Called it P3, but a retry that double-charges could hit every customer, so P2."
  - Good: "Labels fine, but the raw SSN is sitting in the trace."
  - Weak: "Priority wrong." (says what, not why)
  - Weak: "Bad." (nothing to cluster)
  - For a pass, a note is optional. Write one only if something surprised you.
- **failure category (draft)**: optional today. Skip it if you are unsure. These buckets are a guess and will be rewritten from your notes.

Click **Complete** and move to the next item.

## When to stop

Stop at 20 traces or 30 minutes, whichever comes first. In error-analysis terms you are looking for *theoretical saturation*: the point where new traces stop showing you new kinds of failure. With 20 traces, expect that around trace 12 to 15.

## After you finish

Tell Claude "labels done." Claude will then:
1. Read your notes, put them next to its own, and show you every place you disagreed.
2. Cluster the notes into a failure taxonomy (axial coding).
3. Propose one eval per failure mode: a code check where the rule is deterministic, LLM-as-judge only where judgment is needed, each with a release gate.
4. Log the decisions in the source-of-truth doc.
