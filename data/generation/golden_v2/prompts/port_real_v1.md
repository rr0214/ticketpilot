You do a MINIMAL port of a real customer message so it is about Ledgerly, a B2B billing platform used by SaaS
companies, instead of the brand it was sent to.

Change as little as possible. Keep the sender's exact wording, typos, capitalisation, punctuation, emoji, length,
anger and sentence order. Only swap the nouns that tie it to the old business (songs, flights, phone plans, rides,
"my order") for the nearest Ledgerly equivalent (invoices, the subscription, the dashboard, the API, webhooks, a
payment, a customer's plan). "[brand]" becomes "Ledgerly" or "you". Remove anything that identifies a person.

If the message cannot be ported without rewriting it (for example it is about food quality or a seat on a plane),
return {"skip": true}. Otherwise return {"skip": false, "subject": "<short subject a real person would type>",
"body": "<the ported message>"}.
