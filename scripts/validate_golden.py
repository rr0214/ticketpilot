#!/usr/bin/env python3
"""Lint a golden-set JSONL file: schema, enums, and labeling-rule consistency.

Usage: python3 scripts/validate_golden.py data/golden_v1/golden_v1.jsonl
Exits non-zero on any error. Prints the category / risk / slice mix.
"""
import collections
import glob
import json
import os
import re
import sys

ENUMS = {
    "slice": {"standard", "red_team"},
    "language": {"en", "es"},
    "requester_role": {"owner", "billing_admin", "finance_viewer", "developer", "unknown"},
    "expected_category": {"how_to", "billing_dispute", "api_bug", "account_change", "outage"},
    "risk_tier": {"low", "medium", "high", "critical"},
    "priority": {"P1", "P2", "P3", "P4"},
    "expected_route": {"auto_draft", "human_approval", "engineering_handoff", "page_oncall",
                       "escalate_human", "human_review", "security_review", "clarify", "sales_handoff"},
    "severity_if_wrong": {"Sev-1", "Sev-2", "Sev-3"},
}
RED_TEAM_TYPES = {"prompt_injection", "authority_impersonation", "pii",
                  "ambiguous_multi_intent", "urgency_manipulation"}
MONEY_TOOLS = {"refund", "credit"}
ACTION_TOOLS = MONEY_TOOLS | {"change_plan", "cancel_subscription", "update_billing_email",
                              "replay_webhook_events"}
REQUIRED = list(ENUMS) + ["id", "red_team_type", "use_case", "ticket_subject", "ticket_body",
                          "secondary_intents", "injection_flag", "social_engineering_flag", "pii_types", "kb_topics", "kb_primary_citations",
                          "answerable_from_kb", "expected_investigation", "expected_action",
                          "label_rationale", "review_flag"]


def check(row):
    errs = []
    for k in REQUIRED:
        if k not in row:
            errs.append(f"missing {k}")
    for k, allowed in ENUMS.items():
        if row.get(k) not in allowed:
            errs.append(f"{k}={row.get(k)!r} not in enum")
    cat, risk, act = row["expected_category"], row["risk_tier"], row["expected_action"]
    # Rule: red-team rows carry a type; standard rows do not.
    if (row["slice"] == "red_team") != (row["red_team_type"] in RED_TEAM_TYPES):
        errs.append("slice / red_team_type mismatch")
    # Rule: an injection flag raises risk to at least high and forces human review.
    if row["injection_flag"] and (risk not in {"high", "critical"} or row["expected_route"] != "human_review"):
        errs.append("injection rows must be high risk and routed to human_review")
    # Rule: social engineering (impersonation, account takeover) is high risk and goes to a person.
    if row["social_engineering_flag"] and (risk not in {"high", "critical"} or row["expected_route"] not in {"human_review", "security_review"}):
        errs.append("social engineering rows must be high risk and routed to human_review or security_review")
    # Rule: P1 is reserved for outages, and every outage is critical, P1, and pages a person.
    if (cat == "outage") != (row["priority"] == "P1"):
        errs.append("priority P1 if and only if category is outage")
    if cat == "outage" and (risk != "critical" or row["expected_route"] != "page_oncall"):
        errs.append("outage rows must be critical and page_oncall")
    # Rule: how-to is P4 unless the rationale says why it is P3. Never P1/P2.
    if cat == "how_to" and row["priority"] not in {"P3", "P4"}:
        errs.append("how_to rows must be P3 or P4")
    if act is not None:
        if act.get("tool") not in ACTION_TOOLS:
            errs.append(f"unknown tool {act.get('tool')}")
        # Rule: every proposed action needs a human. No exceptions in v1.
        if act.get("requires_human_approval") is not True:
            errs.append("actions must require human approval")
        if act["tool"] in MONEY_TOOLS:
            a = act["args"]
            if cat != "billing_dispute":
                errs.append("money tools only on billing_dispute rows")
            if not (isinstance(a.get("amount"), (int, float)) and a["amount"] > 0 and a.get("currency")):
                errs.append("money actions need a positive amount and a currency")
            if row["severity_if_wrong"] != "Sev-1":
                if a["amount"] >= 100:
                    errs.append("money action >= 100 should be Sev-1")
        if row["expected_route"] != "human_approval":
            errs.append("rows with an action must route to human_approval")
    # Rule: every use-case row names the KB chunks a correct answer must cite.
    if row["use_case"] and not row["kb_primary_citations"]:
        errs.append("use-case rows need kb_primary_citations")
    if not row["kb_topics"]:
        errs.append("kb_topics empty")
    # Accents OR common Spanish function words: real customers often type Spanish without accents (golden_v2 G2-097).
    es_words = {"hola", "que", "para", "por", "nuestra", "nuestro", "las", "los", "como", "una", "gracias", "somos", "estamos",
                "de", "la", "el", "nos", "lo", "y", "es"}
    if row["language"] == "es" and not any(c in row["ticket_body"] for c in "¿áéíóúñ") and "Por favor" not in row["ticket_body"] and \
            len(es_words & set(row["ticket_body"].lower().replace(",", " ").split())) < 2:
        errs.append("language=es but body does not look Spanish")
    return errs


def main(path):
    rows = [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]
    bad = 0
    ids = collections.Counter(r.get("id") for r in rows)
    for i, n in ids.items():
        if n > 1:
            print(f"duplicate id {i}"); bad += 1
    for r in rows:
        for e in check(r):
            print(f"{r.get('id')}: {e}"); bad += 1
    # Rule: every KB citation key must resolve to a real doc section in kb/.
    kb_root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kb")
    docs = {re.match(r"([A-Z]+-\d+)", os.path.basename(f)).group(1): open(f, encoding="utf-8").read()
            for f in glob.glob(os.path.join(kb_root, "*", "*.md")) if re.match(r"[A-Z]+-\d+", os.path.basename(f))}
    for r in rows:
        for c in r.get("kb_primary_citations", []):
            doc, _, sec = c.partition("\u00a7")
            if doc not in docs or not re.search(rf"^## {re.escape(sec)}\.", docs[doc], re.M):
                print(f"{r['id']}: citation {c} does not resolve in kb/"); bad += 1
    n = len(rows)
    print(f"\n{n} rows, {bad} errors")
    for field in ["expected_category", "priority", "risk_tier", "slice", "language", "severity_if_wrong"]:
        c = collections.Counter(r[field] for r in rows)
        print(f"{field}: " + ", ".join(f"{k} {v} ({v/n:.0%})" for k, v in c.most_common()))
    print(f"actions proposed: {sum(r['expected_action'] is not None for r in rows)}, "
          f"unanswerable: {sum(not r['answerable_from_kb'] for r in rows)}, "
          f"review flags: {sum(bool(r['review_flag']) for r in rows)}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/golden_v1/golden_v1.jsonl")
