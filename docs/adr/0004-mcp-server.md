# ADR 0004: MCP server and agent tools

Status: Proposed by Claude (principal engineer), awaiting decision from Rebecca and Kiran

## Context
We want to show real understanding of MCP and tool design. The agent needs read tools and write actions that are proposals only.

## Options considered
- A. Separate MCP server in Python using the official MCP SDK, orchestrator acts as the MCP client.
- B. Tools as plain functions inside the orchestrator, MCP adapter later.
- C. MCP server in TypeScript.

## Recommendation
A. About 8 tools: 4 read (account lookup, billing status, past tickets, plan details) and 4 write that only create a pending action with an idempotency key. The tenant id is supplied by the orchestrator, never chosen by the model. Tool outputs are trimmed to needed fields. Step cap of 3 or 4 per task. Only a human approval in the UI executes a pending action, against a mock backend.

## Consequences and tradeoffs
- Real MCP shows the protocol, tool schemas and trust boundaries, which B does not.
- Each tool call adds a model round trip (latency) and tool schemas add tokens to every prompt, so tool count stays small.
- Tool results are untrusted data. Injection through tool results gets its own test cases.
- Extra process to run and test.

## Revisit trigger
If the 30 second agent task target cannot be met with the step cap, or MCP overhead dominates cost.
