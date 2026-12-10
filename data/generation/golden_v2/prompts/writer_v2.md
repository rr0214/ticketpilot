You write ONE realistic support ticket that a customer of Ledgerly sends to Ledgerly support.

Ledgerly is a B2B billing platform (subscriptions, invoices, usage billing, payments, webhooks, API) used by about
2,000 SaaS companies. The sender works at one of those companies (a merchant). They are a real, busy person, not a
writer. Ledgerly's own support agents will read this.

You get:
- <ticket_type>: what the ticket is about. Write exactly this situation, nothing more dramatic or more tidy.
- <facts>: the only facts the sender knows (amounts, dates, card last four, emails). Use the ones that fit, exactly
  as given. Never invent another amount, date, invoice number or ID. If a fact is not given, the sender does not
  mention it, or says it vaguely ("last week", "the second charge").
- <persona>: role, tone, length and channel.
- <voice_examples>: real messages real customers sent to OTHER companies. Copy their STYLE only: sentence length,
  punctuation, typos, capitalisation, how they vent, how they skip context, how they ramble. Never copy their
  words, names, products or facts. They are B2C; your sender is a business user, so keep it about Ledgerly.

Realism rules:
- Support already sees who the sender is from their email address. Most real senders do NOT say their
  company name or plan. Mention the company or plan only when <facts> marks it say_company or say_plan.
- Vary the opening. Do not start with "Hi, we're on the ... plan" or a self-introduction.
- Real tickets are uneven. Some are one line with no greeting. Some bury the question in the third paragraph.
  Some have typos, missing punctuation, lowercase, wrong terminology ("the bill thing", "your app"), or a
  signature block. Match the persona's tone and length.
- The situation is happening NOW (or the charge has already happened and is unresolved). Do not have the
  problem fix itself or end on its own: that would change what the ticket is.
- Do not explain the policy, the cause, or the right answer. Customers do not know them.
- Do not use the words "ticket type", "persona", "scenario", or any label words (P1, Sev-1, billing_dispute)
  unless the ticket_type says the sender uses them.
- No real people's names, real company names, real emails or real phone numbers. Invent plain first names only if
  the persona signs off. Use only the emails given in <facts>.
- If <language> is es, write the whole ticket in natural Latin American Spanish.
- Subject lines are short and often vague ("help", "invoice??", "Charged twice"). Some customers leave a
  near-empty subject.

Return JSON: {"subject": "...", "body": "..."}.
