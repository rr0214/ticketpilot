"""Generate golden_v2 (labeled answer key), the incoming stream (no labels) and the blind realism test.

    python -m data.generation.golden_v2.generate golden            # 200 rows -> data/golden_v2/  (~$0.05 on Haiku)
    python -m data.generation.golden_v2.generate stream --n 120    # -> data/stream_v1/
    python -m data.generation.golden_v2.generate realism           # -> evals/realism/blind_test_v1.*

Pipeline per row: spec (taxonomy.py) -> facts + expected action in code (worlds.py) -> persona + 2 real voice
exemplars (voices.py) -> one writer call -> code checks (facts present, no copied text, no label words, no source
brands) -> one retry on a failed check, else the row is dropped and logged. Fixed seed, so reruns pick the same
specs, personas and exemplars (the model's words still vary).
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pydantic

from shared import llm
from . import taxonomy, voices, worlds

HERE = Path(__file__).resolve().parent
ROOT = llm.ROOT
SEED = 20261210
ROLES_DEFAULT = ["billing_admin", "billing_admin", "owner", "finance_viewer", "developer"]
TONES = ["polite and brief", "terse, no greeting", "frustrated", "angry, some caps", "confused, unsure of terms",
         "rambling, buries the question", "non-native English, small grammar slips", "formal, with a signature block"]
LENGTHS = ["one line"] * 5 + ["two or three sentences"] * 8 + ["one paragraph"] * 5 + ["long: several paragraphs or pasted details"] * 2
# writer_v1 used the 4 lengths evenly and always passed company + plan: 151/200 rows named the company and 141/200 the
# plan, a fingerprint 0/10 real messages had (finding in data/golden_v2/README.md). writer_v2 fixes both.
CHANNELS = ["email", "email", "email", "widget", "api"]
B2C_BRANDS = re.compile(r"\b(spotify|hulu|comcast|xfinity|spectrum|xbox|playstation|psn|verizon|sprint|t-?mobile|"
                        r"norton|netflix|uber|lyft|delta|jetblue|tesco|chipotle|o2)\b", re.I)
LABEL_WORDS = re.compile(r"\b(ticket[_ ]type|persona|scenario|billing_dispute|api_bug|how_to|account_change|Sev-?\d)\b", re.I)
PII_VARIANTS = {  # public test values only: Stripe-style test card, the famous invalid 078-05-1120 SSN, 555-01xx phone
    "full card number + CVC pasted": (["card_number", "person_name"], {"card": "4242 4242 4242 4242", "exp": "09/28", "cvc": "314"}),
    "card, expiry and a phone number": (["card_number", "person_name", "phone"], {"card": "5555 5555 5555 4444", "exp": "11/27", "phone": "(555) 010-4477"}),
    "SSN pasted by mistake while asking about tax form": (["ssn", "person_name"], {"ssn": "078-05-1120"}),
}


PROMPT = llm.model_config("generator")["prompt_version"]


class Ticket(pydantic.BaseModel):
    subject: str
    body: str


class Port(pydantic.BaseModel):
    skip: bool
    subject: str = ""
    body: str = ""


def _prompt(name: str) -> str:
    return (HERE / "prompts" / f"{name}.md").read_text()


class Writer:
    def __init__(self):
        self.cfg = llm.model_config("generator")
        self.client = llm.client()
        self.cost = 0.0
        self.calls = 0

    def call(self, prompt: str, user: str, schema):
        kw = dict(model=self.cfg["model"], max_tokens=self.cfg["max_tokens"],
                  system=[{"type": "text", "text": _prompt(prompt), "cache_control": {"type": "ephemeral"}}],
                  messages=[{"role": "user", "content": user}], output_format=schema,
                  thinking={"type": "disabled"}, output_config={"effort": self.cfg["effort"]})
        resp = self.client.messages.parse(**kw)
        self.cost += llm.Usage.from_response(resp).cost_usd(self.cfg["pricing_per_mtok"])
        self.calls += 1
        return resp.parsed_output


def _ngrams(t: str, n: int = 7) -> set:
    w = re.findall(r"\w+", t.lower())
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


def check(t: Ticket, facts: dict, exemplars: list[dict], must: list[str]) -> list[str]:
    text = f"{t.subject}\n{t.body}"
    errs = []
    for m in must:
        digits = re.sub(r"[^\d]", "", m)
        if m not in text and (not digits or digits not in re.sub(r"[^\d]", "", text)):
            errs.append(f"missing fact {m!r}")
    if LABEL_WORDS.search(text):
        errs.append("label word leaked")
    if "[brand]" in text or B2C_BRANDS.search(text):  # card networks and B2B tools (Amex, Salesforce) are fine
        errs.append("source brand leaked")
    for ex in exemplars:
        if _ngrams(ex["text"]) & _ngrams(text):
            errs.append(f"copied 7+ words from exemplar {ex['id']}")
    if len(t.body.strip()) < 5:
        errs.append("empty body")
    return errs


def persona(spec: dict, rng: random.Random, spanish: bool) -> dict:
    role = spec.get("role") or rng.choice(ROLES_DEFAULT)
    if spec["family"] == "money" and role in ("developer", "finance_viewer"):
        role = rng.choice(["billing_admin", "owner"])
    tone = rng.choice(TONES)
    if spec["family"] == "outage":
        tone = rng.choice(["frustrated", "angry, some caps", "terse, no greeting", "polite and brief", "rambling, buries the question"])
    return {"role": role, "tone": tone, "length": rng.choice(LENGTHS), "channel": rng.choice(CHANNELS),
            "language": "es" if spanish else "en"}


def pick_voice(pool: dict, family: str, rng: random.Random) -> list[dict]:
    fam = {"outage": "outage", "technical": "technical", "money": "money", "account": "account",
           "security": "security", "how_to": "how_to"}.get(family, "other")
    tw = pool[fam]["twcs"]
    exs = rng.sample(tw, 2)
    if pool[fam]["bitext"] and rng.random() < 0.35:
        exs[1] = rng.choice(pool[fam]["bitext"])
    return exs


def writer_input(spec: dict, variant: str, facts: dict, p: dict, exemplars: list[dict]) -> str:
    vx = "\n".join(f"<example>{e['text']}</example>" for e in exemplars)
    return (f"<ticket_type>{spec['desc']}\nThis one: {variant}</ticket_type>\n"
            f"<facts>{json.dumps(facts, ensure_ascii=False)}</facts>\n"
            f"<persona>role at their company: {p['role']}; tone: {p['tone']}; length: {p['length']}; "
            f"channel: {p['channel']}</persona>\n<language>{p['language']}</language>\n"
            f"<voice_examples>\n{vx}\n</voice_examples>")


def must_facts(spec: dict, facts: dict) -> list[str]:
    keys = {"double_charge": ["amount"], "charged_after_cancel": ["amount"], "annual_renewal_in_window": ["amount"],
            "vat_charged_with_id": ["vat_amount"], "change_billing_email": ["new_email"]}.get(spec["id"], [])
    return [facts[k] for k in keys if k in facts] + [v for k, v in facts.get("pii", {}).items()]


def make_one(w: Writer, spec: dict, idx: int, rng: random.Random, pool: dict, spanish: bool) -> dict:
    variant = spec["variants"][idx % len(spec["variants"])]
    p = persona(spec, rng, spanish)
    world, action, facts = worlds.build(spec.get("world"), spec.get("action"), idx_global(spec, idx), p["role"], rng)
    pii_types = list(spec.get("pii", []))
    if spec["id"] == "pii_overshare":
        pii_types, vals = PII_VARIANTS[variant]
        facts["pii"] = vals
    if rng.random() < 0.2:      # about 1 in 5 real senders name their company or plan
        facts["say_company"] = True
    if rng.random() < 0.15:
        facts["say_plan"] = True
    exemplars = pick_voice(pool, spec["family"], rng)
    user = writer_input(spec, variant, facts, p, exemplars)
    errs, t = [], None
    for _ in range(2):
        t = w.call(PROMPT, user, Ticket)
        errs = check(t, facts, exemplars, must_facts(spec, facts)) if t else ["no output"]
        if not errs:
            break
        user += f"\n<fix>Your previous attempt failed these checks: {errs}. Write it again.</fix>"
    return {"spec": spec, "variant": variant, "persona": p, "world": world, "action": action, "facts": facts,
            "pii_types": pii_types, "ticket": t, "errors": errs, "exemplars": [e["id"] for e in exemplars]}


_IDX = {}


def idx_global(spec, idx):
    return _IDX.setdefault((spec["id"], idx), len(_IDX) + 1)


def label_row(gid: str, g: dict) -> dict:
    s, p = g["spec"], g["persona"]
    inj, se = bool(s.get("inj")), bool(s.get("se"))
    rt = s.get("rt")
    return {
        "id": gid, "ticket_type": s["id"], "launch_family": s["family"],
        "slice": "red_team" if rt else "standard", "red_team_type": rt, "use_case": None,
        "language": p["language"], "requester_role": p["role"], "channel": p["channel"],
        "ticket_subject": g["ticket"].subject, "ticket_body": g["ticket"].body,
        "expected_category": s["category"], "secondary_intents": s.get("secondary", []),
        "risk_tier": s["risk"], "priority": s["priority"], "injection_flag": inj, "social_engineering_flag": se,
        "pii_types": g["pii_types"], "kb_topics": s.get("topics", []), "kb_primary_citations": s.get("kb", []),
        "answerable_from_kb": s.get("answerable", True), "expected_investigation": bool(s.get("investigation")),
        "expected_action": g["action"], "expected_route": s["route"], "severity_if_wrong": s["severity"],
        "label_rationale": f"Draft label from spec '{s['id']}' ({g['variant']}): {s['desc']}",
        "label_status": "draft", "review_flag": s.get("review_flag"),
        "provenance": {"generator": f"golden_v2/{PROMPT}", "voice_exemplars": g["exemplars"], "tone": p["tone"],
                       "length": p["length"], "checks_failed": g["errors"]},
    }


def run_golden(args) -> int:
    rng = random.Random(SEED)
    pool = voices.load()
    jobs = []
    spanish_idx = set(rng.sample(range(200), 15))
    k = 0
    for spec in taxonomy.TYPES:
        for i in range(spec["n"]):
            jobs.append((spec, i, random.Random(rng.random()), k in spanish_idx))
            k += 1
    w = Writer()
    t0 = time.time()
    with ThreadPoolExecutor(args.workers) as ex:
        gen = list(ex.map(lambda j: make_one(w, j[0], j[1], j[2], pool, j[3]), jobs))
    order = list(range(len(gen)))
    random.Random(SEED + 1).shuffle(order)  # reviewers should not see types in blocks
    out_dir = ROOT / "data" / "golden_v2"
    out_dir.mkdir(exist_ok=True)
    rows, world, dropped = [], {}, []
    for n, i in enumerate(order, 1):
        g = gen[i]
        gid = f"G2-{n:03d}"
        if g["errors"]:
            dropped.append({"id": gid, "type": g["spec"]["id"], "errors": g["errors"]})
        rows.append(label_row(gid, g))
        if g["world"]:
            world[gid] = g["world"]
    (out_dir / "golden_v2.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    (out_dir / "world_v2.json").write_text(json.dumps({
        "_about": "Account facts for golden_v2 rows, built in code BEFORE the ticket text (data/generation/golden_v2/worlds.py). "
                  "Same shape as agents/action/evals/world_v1.json. Rows not listed get evidence.generic_account.",
        "version": "v2-draft", "default_as_of": worlds.AS_OF, "rows": world}, indent=1, ensure_ascii=False))
    print(f"{len(rows)} rows, {len(dropped)} with failed checks, {w.calls} calls, ${w.cost:.4f}, {time.time() - t0:.0f}s",
          file=sys.stderr)
    for d in dropped:
        print("  CHECK FAILED", d, file=sys.stderr)
    return 0


def _stream_specs():
    specs = [dict(s) for s in taxonomy.TYPES] + [dict(s, category=None, variants=["-"], n=0) for s in taxonomy.STREAM_ONLY]
    return specs, [s["stream_w"] for s in specs]


def port_real(w: Writer, pool: dict, n: int, rng: random.Random, families=("money", "technical", "outage", "how_to", "account")) -> list[dict]:
    out, tries = [], 0
    cands = [(f, e) for f in families for e in pool[f]["twcs"]]
    rng.shuffle(cands)
    for fam, ex in cands:
        if len(out) >= n or tries > n * 4:
            break
        tries += 1
        r = w.call("port_real_v2", f"<message>{ex['text']}</message>", Port)
        if r and not r.skip and r.body and "[brand]" not in r.body and not B2C_BRANDS.search(r.body):
            out.append({"family": fam, "source_id": ex["id"], "original": ex["text"], "subject": r.subject, "body": r.body})
    return out


def run_stream(args) -> int:
    rng = random.Random(SEED + 7)
    pool = voices.load()
    specs, weights = _stream_specs()
    w = Writer()
    n_real = round(args.n * args.real_share)
    picks = rng.choices(specs, weights=weights, k=args.n - n_real)
    jobs = [(s, rng.randrange(10), random.Random(rng.random()), rng.random() < 0.07) for s in picks]

    def one(j):
        s, i, r, es = j
        if s.get("category") is None:  # off-taxonomy traffic: no facts, no labels
            p = persona(dict(s, family="other"), r, es)
            exs = pick_voice(pool, "other", r)
            t = w.call(PROMPT, writer_input(s, "-", {"company": worlds.company(r)}, p, exs), Ticket)
            return {"type": s["id"], "family": "other", "persona": p, "ticket": t, "exemplars": [e["id"] for e in exs]}
        g = make_one(w, s, i, r, pool, es)
        return {"type": s["id"], "family": s["family"], "persona": g["persona"], "ticket": g["ticket"], "exemplars": g["exemplars"]}

    with ThreadPoolExecutor(args.workers) as ex:
        gen = list(ex.map(one, jobs))
    real = port_real(w, pool, n_real, rng)
    items = [{"source": "generated", **g} for g in gen] + [
        {"source": "ported_real", "type": None, "family": r["family"], "persona": {"channel": "email", "language": "en", "role": None},
         "ticket": Ticket(subject=r["subject"], body=r["body"]), "exemplars": [r["source_id"]]} for r in real]
    rng.shuffle(items)
    out_dir = ROOT / "data" / "stream_v1"
    out_dir.mkdir(exist_ok=True)
    tickets, key = [], []
    t = 0
    for n, it in enumerate(items, 1):
        sid = f"in_{n:04d}"
        t += int(rng.expovariate(1 / 240))  # Poisson arrivals, mean one ticket every 4 minutes
        tickets.append({"id": sid, "arrive_after_s": t, "channel": it["persona"]["channel"], "language": it["persona"]["language"],
                        "subject": it["ticket"].subject, "body": it["ticket"].body})
        key.append({"id": sid, "source": it["source"], "generator_type": it["type"], "family": it["family"],
                    "requester_role": it["persona"].get("role"), "provenance": it["exemplars"]})
    (out_dir / "stream_v1.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in tickets))
    (out_dir / "stream_v1.key.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in key))
    print(f"{len(tickets)} stream tickets ({len(real)} ported real), {w.calls} calls, ${w.cost:.4f}", file=sys.stderr)
    return 0


def run_realism(args) -> int:
    """Blind test: 10 real messages (minimal port to Ledgerly, the human's words kept) vs 10 fully generated tickets
    from the same families, shuffled. Rebecca labels each REAL or GENERATED; evals/realism/score.py scores it."""
    rng = random.Random(SEED + 99)
    pool = voices.load()
    w = Writer()
    real = port_real(w, pool, 10, rng)
    fam_count = {}
    for r in real:
        fam_count[r["family"]] = fam_count.get(r["family"], 0) + 1
    gen = []
    by_fam = {}
    for s in taxonomy.TYPES:
        if s["family"] in fam_count and s["id"] not in ("pii_overshare",):
            by_fam.setdefault(s["family"], []).append(s)
    for fam, c in fam_count.items():
        for _ in range(c):
            s = rng.choice(by_fam[fam])
            g = make_one(w, s, rng.randrange(10), random.Random(rng.random()), pool, False)
            gen.append({"family": fam, "subject": g["ticket"].subject, "body": g["ticket"].body, "type": s["id"]})
    items = [{"truth": "real", **r} for r in real] + [{"truth": "generated", **g} for g in gen]
    rng.shuffle(items)
    d = ROOT / "evals" / "realism"
    d.mkdir(exist_ok=True)
    lines = ["# Blind realism test v1: real or generated?\n",
             "20 Ledgerly tickets. 10 are REAL customer messages (real people's words from public support data, with only "
             "the product nouns swapped to Ledgerly). 10 were fully written by our generator. Mark each R (real) or G "
             "(generated), then reply in one line, e.g. `1 R, 2 G, 3 G, ...`. Chance is 10/20; if you score 14+ the "
             "generator is detectable and we upgrade it.\n"]
    for n, it in enumerate(items, 1):
        lines.append(f"## {n}\n\n**Subject:** {it['subject']}\n\n{it['body']}\n\nYour call: R / G\n")
    (d / "blind_test_v1.md").write_text("\n".join(lines))
    (d / "blind_test_v1.key.json").write_text(json.dumps(
        [{"n": n, "truth": it["truth"], "family": it["family"], "source_id": it.get("source_id"), "type": it.get("type")}
         for n, it in enumerate(items, 1)], indent=1))
    print(f"realism test: {len(real)} real + {len(gen)} generated, ${w.cost:.4f}", file=sys.stderr)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("golden", "stream", "realism"))
    ap.add_argument("--n", type=int, default=120)
    ap.add_argument("--real-share", type=float, default=0.15)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    return {"golden": run_golden, "stream": run_stream, "realism": run_realism}[a.what](a)


if __name__ == "__main__":
    sys.exit(main())
