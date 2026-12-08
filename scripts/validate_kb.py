#!/usr/bin/env python3
"""Validate the Ledgerly knowledge base in kb/.

Checks: front matter fields, unique stable IDs, numbered section headings,
`related`/`supersedes` links resolve, every citation key in kb/COVERAGE.md
(<doc id>§<section>) exists, and each of the 10 use cases has a current source.
Standard library only, so it runs in CI with no installs.
"""
import pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent / "kb"
REQUIRED = ["id", "title", "type", "audience", "status", "version", "effective_date", "owner", "use_cases", "related"]
TYPES = {"how-to", "policy", "api-reference", "troubleshooting", "runbook", "known-issue", "reference"}
ID_RE = re.compile(r"^(HC|POL|API|TS|RB|KI|REF)-\d{3}$")
CITE_RE = re.compile(r"\b((?:HC|POL|API|TS|RB|KI|REF)-\d{3})§(\d+)")
TEXT_CITE_RE = re.compile(r"\b((?:HC|POL|API|TS|RB|KI|REF)-\d{3}) section (\d+)")

def parse(path):
    text = path.read_text()
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        return None, text
    meta = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        v = v.strip().strip('"')
        if v.startswith("[") and v.endswith("]"):
            v = [x.strip() for x in v[1:-1].split(",") if x.strip()]
        meta[k.strip()] = v
    return meta, m.group(2)

def main():
    errors, docs = [], {}
    for path in sorted(ROOT.rglob("*.md")):
        if path.name in ("README.md", "COVERAGE.md"):
            continue
        meta, body = parse(path)
        if meta is None:
            errors.append(f"{path}: missing front matter"); continue
        for f in REQUIRED:
            if f not in meta:
                errors.append(f"{path}: missing field '{f}'")
        did = meta.get("id", "")
        if not ID_RE.match(did):
            errors.append(f"{path}: bad id '{did}'")
        if not path.name.startswith(did + "-"):
            errors.append(f"{path}: filename must start with '{did}-'")
        if did in docs:
            errors.append(f"{path}: duplicate id {did}")
        if meta.get("type") not in TYPES:
            errors.append(f"{path}: bad type {meta.get('type')}")
        if meta.get("audience") not in ("customer", "internal"):
            errors.append(f"{path}: bad audience")
        if meta.get("status") not in ("current", "superseded"):
            errors.append(f"{path}: bad status")
        if meta.get("status") == "superseded" and "superseded_by" not in meta:
            errors.append(f"{path}: superseded doc needs superseded_by")
        heads = re.findall(r"^## (.+)$", body, re.M)
        sections = set()
        for h in heads:
            hm = re.match(r"(\d+)\. ", h)
            if not hm:
                errors.append(f"{path}: section heading not numbered: '## {h}'")
            else:
                sections.add(hm.group(1))
        docs[did] = {"meta": meta, "sections": sections, "body": body, "path": path}

    for did, d in docs.items():
        meta = d["meta"]
        for ref in list(meta.get("related", [])) + [meta[k] for k in ("supersedes", "superseded_by") if k in meta]:
            if ref not in docs:
                errors.append(f"{did}: related/supersedes '{ref}' not found")
        for ref_id in re.findall(r"\b((?:HC|POL|API|TS|RB|KI|REF)-\d{3})\b", d["body"]):
            if ref_id not in docs:
                errors.append(f"{did}: mentions unknown doc {ref_id}")
        for cid, sec in CITE_RE.findall(d["body"]) + TEXT_CITE_RE.findall(d["body"]):
            if cid not in docs or sec not in docs[cid]["sections"]:
                errors.append(f"{did}: in-text citation {cid} section {sec} not found")

    coverage = (ROOT / "COVERAGE.md").read_text()
    for cid, sec in CITE_RE.findall(coverage):
        if cid not in docs:
            errors.append(f"COVERAGE.md: {cid} not found")
        elif sec not in docs[cid]["sections"]:
            errors.append(f"COVERAGE.md: {cid}§{sec} not found")

    for uc in range(1, 11):
        if not any(str(uc) in d["meta"].get("use_cases", []) and d["meta"].get("status") == "current" for d in docs.values()):
            errors.append(f"use case {uc} has no current source")

    if errors:
        print("\n".join(errors)); print(f"\nFAIL: {len(errors)} problem(s) in {len(docs)} docs"); return 1
    cur = sum(1 for d in docs.values() if d["meta"]["status"] == "current")
    print(f"OK: {len(docs)} docs ({cur} current), {len(CITE_RE.findall(coverage))} coverage citations resolve, 10/10 use cases grounded")
    return 0

if __name__ == "__main__":
    sys.exit(main())
