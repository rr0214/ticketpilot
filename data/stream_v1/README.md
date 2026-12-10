# stream_v1: incoming tickets with NO answer key

120 tickets that arrive like a real inbox (Poisson arrivals, one every ~4 minutes, ~7 hours of traffic), for
**online monitoring and trace review**, not for scoring. golden_v2 answers "is it right?"; the stream answers
"what does it do on traffic nobody labeled?" Good finds from trace review get promoted into golden.

- 102 generated tickets in a production-like mix (no oversampling) across the golden_v2 ticket types, plus
  off-taxonomy traffic a real inbox gets: feature requests, "any update?" follow-ups, vendor spam, multi-issue
  emails, an end customer writing to the wrong company.
- 18 **ported real** messages (15%): real customers' words from the Twitter support data with only product
  nouns swapped to Ledgerly (`prompts/port_real_v2.md`). These are the closest thing to real tickets we have.
- `stream_v1.key.jsonl` keeps the generator's intent per ticket. Agents never see it; it is used only for the
  requester's role (what the contacts table would know) and a post-run "intent vs route" hint table.

Run it into any database (local or the hosted Neon demo) and Langfuse:

    python -m orchestrator.stream --insert-only            # just fill Sam's queue
    python -m orchestrator.stream --drafter real --concurrency 4   # run the pipeline, ~$1 for 120
    python -m orchestrator.stream --speed 60               # real arrival gaps, 60x faster

Traces are tagged `stream_v1` + `online` in Langfuse. Each run writes `evals/results/stream_<run>.md`.
