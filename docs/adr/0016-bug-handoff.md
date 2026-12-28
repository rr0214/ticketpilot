# ADR 0016: One bug report per real bug, with a count of the customers who hit it

- Status: Proposed (Rebecca asked for the already-logged check and the count, and approved the build, on 2026-12-28; the items under "Proposed defaults" are for her to confirm)
- Date: 2026-12-28
- Builds on: ADR 0011 (orchestrator), ADR 0013 (investigation agent), ADR 0015 (end labels)

## Decision
1. **Is it our bug?** Code reads the investigation agent's finding. That finding can be wrong (its eval gate is not met), so it only suggests. A ticket is set aside as "not our bug" only when the cause is *found* and the fix is the customer's. If the ticket names a Ledgerly SDK it still goes to Sam, because GS-037 shows the agent blaming customers for our SDK. Sam can overrule "not our bug".
2. **Already logged?** Code links a ticket by itself only when the product area AND a specific error code match exactly one open bug. A bare "500" or "TypeError" never links. Anything softer shows Sam up to 3 candidates.
3. **Count customers.** Counted from the linked tickets on each read, never stored. One customer writing five times is one customer. An unknown sender adds a ticket, not a customer.
4. **A new bug needs a named person.** The database refuses a bug, or an unclear link, without one. "Not the same bug" undoes a link, and code never links that pair again.
5. **The reply is fixed text**, in English or Spanish: the bug number and the day of the next update, never a fix date.
6. **Outages and flagged tickets are left out.** On-call already has the first; a person verifies the second.

IDs continue the knowledge base's scheme: KI-001 already names ENG-4471, so new bugs start at ENG-4472. The tracker is a table inside this project, not Jira.

## tkt_0009 is an already-logged case
The customer must change their handler, but KI-001 lists the silent API upgrade behind it as an open Ledgerly bug, and runbook RB-004 section 1 says to link such tickets instead of opening a new one. So it never creates a bug: Sam is offered ENG-4471. The reply that explains the workaround is kept.

## Measured
- **Live, 15 seed tickets, run twice ($0.19 and $0.15):** both runs gave tkt_0009 -> offered ENG-4471, tkt_0010 -> paged with no bug report, tkt_0013/14/15 -> three drafts. In the console, logging tkt_0013 linked tkt_0014 by code and offered the bug on tkt_0015: 3 customers, 1 bug.
- **Already logged?** 45 realistic tickets, 16 problems, DRAFT labels: 0 wrong links. For 29 repeats, the right bug was first for 24 and in the top 3 for 26. 6 of 16 new problems showed Sam a look-alike.
- **Code linked 0 of those 45**, because none of them quotes a specific error code. On traffic like this Sam confirms every match.
- **Is it our bug?** Three saved golden_v1 runs: 0 of 12 of our bugs dropped, 0 of 15 customer-side tickets shown to Sam. The SDK rule was written after seeing GS-037, so this is not a blind test.

## Proposed defaults (Rebecca to confirm)
Next update within 2 business days. Alert on-call at 10 different customers on one problem within 60 minutes, once per day per problem. The alert is a console banner and an audit row; nothing is sent.

## Alternatives rejected
- **Link on a similar description:** a wrong link hides a new bug under an old one and nobody fixes it. A duplicate report costs a minute.
- **A model to compare unclear cases:** Sam confirms these anyway. Worth adding if Sam's queue of unclear matches grows; saved cases are ready to test it.
- **A model-written reply:** a fixed text cannot be talked into a fix date, and costs $0.
- **A stored counter:** it drifts from the customer list after a re-run or an undo.

## Known gaps
- Spanish tickets match poorly against English bug titles (2 of the 3 misses).
- No reply is actually sent, and nothing pages a phone.
- In the seed database the API request log does not exist, so causes are usually "not confirmed".
