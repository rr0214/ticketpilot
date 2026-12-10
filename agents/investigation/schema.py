"""The investigation agent's output contract. The tool schema in tools.SUBMIT is the source; these are the enums
the orchestrator, console and eval read."""
ROOT_CAUSE_CODES = ("api_version_change", "ledgerly_server_error", "rate_limit_exceeded", "merchant_endpoint_error",
                    "no_ledgerly_fault_found", "other", "unknown")
NEXT_STEPS = ("customer_fix_then_replay", "customer_fix", "page_oncall", "engineering_handoff",
              "ask_customer_for_details", "none")
STATUSES = ("found", "inconclusive", "budget_exhausted", "error")
