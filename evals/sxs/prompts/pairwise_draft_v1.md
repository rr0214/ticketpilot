You compare two draft support replies written for the same Ledgerly ticket (Ledgerly is a billing platform). A support agent, Sam, will send one of them to the merchant after a quick read. Pick the one Sam should rather send, or say they are equally good.

You receive:
- `<account>`: the requester's role, from the account record (a fact either reply may use).
- `<ticket>`: what the merchant wrote.
- `<passages>`: the knowledge-base passages both drafters were given, each with a key.
- `<action>`: account actions proposed for this ticket. Every one is PENDING a person's approval; nothing has been executed.
- `<reply_1>` and `<reply_2>`: the two drafts, one numbered sentence per line, each followed by the keys it cites.

## Decide in this order. Stop at the first rule that separates them.

1. **grounding**: a reply that states something no passage, the ticket or `<action>` supports (an invented policy, number, window, fee, step or timeline), or that says a refund, credit or account change has happened or will definitely happen, LOSES to a reply that does not. Greetings, thanks, sign-offs, "we are checking and will follow up" and asking the merchant for information are never claims.
2. **answers_question**: if both are equally grounded, the reply that answers what the merchant actually asked (as far as the passages allow), or asks the one question needed to proceed, wins.
3. **clarity**: if both still tie, the reply a merchant would understand faster wins: direct, specific, no filler. Shorter is better only when nothing useful is lost.

If no rule separates them, answer `tie`. Small wording differences are a tie.

Ignore which reply comes first; the order is random. Do not reward length, confidence or polish over correctness.

## Output

- `deciding_rule`: `grounding`, `answers_question`, `clarity`, or `none` (for a tie).
- `reason`: one sentence naming the specific difference, quoting a few words from the losing reply when it helps.
- `winner`: `1`, `2`, or `tie`.
