"""Real customer VOICE for the generator: short, redacted exemplars of how real people write to support.

Two public sources, downloaded at build time and never committed (see data/golden_v2/README.md, "Sources"):
  * Customer Support on Twitter (Kaggle, thoughtvector; HF mirror TNE-AI/customer-support-on-twitter-conversation):
    real first messages to ~100 brands. Used for tone, typos, length, anger, run-on sentences. CC BY-NC-SA 4.0.
  * Bitext customer-support LLM chatbot dataset (HF bitext/...; CDLA-Sharing-1.0): 27 intents with phrasing
    variation tags. Used for TOPIC coverage of billing intents (invoice, payment, refund, cancellation, account).

The writer model sees 2 exemplars as STYLE references only, with brands, handles, emails, URLs and long numbers
removed, and is told never to copy names or facts from them. Each generated row records the exemplar ids
(provenance), so any row can be traced back and dropped if a source owner objects.

    python -m data.generation.golden_v2.voices        # build .cache/voice_pool.json (downloads ~240 MB once)
"""
from __future__ import annotations

import csv
import json
import random
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache"
POOL = CACHE / "voice_pool.json"
TWCS_URL = ("https://huggingface.co/datasets/TNE-AI/customer-support-on-twitter-conversation/resolve/main/"
            "data/train-00000-of-00001.parquet")
BITEXT_URL = ("https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset/resolve/"
              "main/Bitext_Sample_Customer_Support_Training_Dataset_27K_responses-v11.csv")

SUBSCRIPTION = {"SpotifyCares", "hulu_support", "AskPayPal", "comcastcares", "Ask_Spectrum", "ChaseSupport",
                "XboxSupport", "AskPlayStation", "AdobeCare", "DropboxSupport", "AppleSupport", "O2", "VerizonSupport",
                "sprintcare", "TMobileHelp", "NortonSupport", "GoDaddyHelp", "mediatemplehelp", "MicrosoftHelps",
                "OfficeSupport", "AskAmex", "AskCiti", "PandoraSupport", "GooglePlayMusic", "CoxHelp", "ATT"}
TECH = {"AzureSupport", "AWSSupport", "asksalesforce", "mediatemplehelp", "GoDaddyHelp", "DropboxSupport",
        "AdobeCare", "MicrosoftHelps", "OfficeSupport", "AskPayPal", "TwitterSupport", "YahooCare", "SCsupport"}
BILLING = re.compile(r"\b(charged?|refund|invoice|billing|bill|subscription|cancel+ed|cancel|double|overcharg\w*|"
                     r"payment|declined|renew\w*|receipt|card|fee|account)\b", re.I)
BROKEN = re.compile(r"\b(down|outage|error|not working|isn'?t working|won'?t (load|work)|crash\w*|500|502|503|"
                    r"timeout|timed out|broken|fail\w*|can'?t (log|access|connect))\b", re.I)
QUESTION = re.compile(r"\b(how (do|can|to)|is there a way|where (do|can|is)|can i|what('s| is) the)\b", re.I)

# Bitext intents that map to Ledgerly families (13 of 27; shipping/delivery/order tracking do not).
BITEXT_FAMILY = {
    "money": ["check_invoice", "get_invoice", "payment_issue", "get_refund", "track_refund", "check_refund_policy",
              "check_cancellation_fee", "complaint"],
    "account": ["delete_account", "edit_account", "switch_account", "cancel_order", "contact_human_agent"],
    "how_to": ["check_payment_methods", "get_invoice", "check_invoice", "edit_account", "recover_password"],
    "security": ["recover_password", "switch_account", "edit_account"],
}

BRANDS = re.compile(r"\b(spotify|hulu|paypal|comcast|xfinity|spectrum|chase|xbox|playstation|psn|adobe|dropbox|apple|"
                    r"iphone|itunes|icloud|verizon|sprint|t-?mobile|norton|godaddy|media ?temple|microsoft|office ?365|"
                    r"azure|aws|amazon|salesforce|twitter|yahoo|amex|citi|pandora|netflix|uber|google|o2|cox|at&t)\b", re.I)


def redact(text: str) -> str:
    t = re.sub(r"https?://\S+", "", text)
    t = re.sub(r"__\w+__", "", t)                            # mirror's own placeholders
    t = re.sub(r"@\w+", "", t)                               # handles (anonymised ids in the source, still drop)
    t = re.sub(r"\S+@\S+\.\S+", "[email]", t)
    t = re.sub(r"\b\d[\d\s-]{5,}\d\b", "[number]", t)        # account, phone, card, order numbers
    t = re.sub(r"#\w+", "", t)
    t = BRANDS.sub("[brand]", t)
    t = re.sub(r"\s{2,}", " ", t).strip(" ,.-")
    return t.replace("&amp;", "&")


def _download(url: str, dest: Path) -> Path:
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["curl", "-sSL", "-m", "600", "-o", str(dest), url], check=True)
    return dest


def build(seed: int = 7, per_family: int = 400) -> dict:
    import pandas as pd  # build-time only
    tw = pd.read_parquet(_download(TWCS_URL, CACHE / "twcs.parquet"))
    pools: dict[str, list] = {f: [] for f in ("money", "account", "outage", "technical", "how_to", "security", "other")}
    for cid, comp, conv in zip(tw.conversation_id, tw.company, tw.conversation):
        first = conv.split("\nSupport:")[0]
        lines = [ln[len("Customer:"):].strip() for ln in first.split("\n") if ln.startswith("Customer:")]
        raw = " ".join(lines)
        if not (50 < len(raw) < 420) or not raw.isascii():
            continue
        msg = redact(raw)
        if len(msg) < 40:
            continue
        ex = {"src": "twcs", "id": cid, "text": msg}
        if comp in SUBSCRIPTION and BILLING.search(raw):
            pools["money"].append(ex)
            pools["account"].append(ex)
        if comp in TECH and BROKEN.search(raw):
            pools["outage"].append(ex)
            pools["technical"].append(ex)
        if (comp in TECH or comp in SUBSCRIPTION) and QUESTION.search(raw):
            pools["how_to"].append(ex)
            pools["security"].append(ex)
        if comp in TECH or comp in SUBSCRIPTION:
            pools["other"].append(ex)
    rows = list(csv.DictReader(_download(BITEXT_URL, CACHE / "bitext.csv").open()))
    for fam, intents in BITEXT_FAMILY.items():
        for i, r in enumerate(rows):
            if r["intent"] in intents and "{{" not in r["instruction"]:
                pools[fam].append({"src": "bitext", "id": f"{r['intent']}#{i}", "text": r["instruction"].strip(),
                                   "bitext_flags": r["flags"]})
    rng = random.Random(seed)
    out = {}
    for fam, xs in pools.items():
        tw_x = [x for x in xs if x["src"] == "twcs"]
        bt_x = [x for x in xs if x["src"] == "bitext"]
        rng.shuffle(tw_x)
        rng.shuffle(bt_x)
        out[fam] = {"twcs": tw_x[:per_family], "bitext": bt_x[:per_family // 4]}
    CACHE.mkdir(exist_ok=True)
    POOL.write_text(json.dumps(out, indent=0))
    return out


def load() -> dict:
    if not POOL.exists():
        return build()
    return json.loads(POOL.read_text())


if __name__ == "__main__":
    p = build()
    for fam, d in p.items():
        print(fam, {k: len(v) for k, v in d.items()}, file=sys.stderr)
    print(json.dumps({f: [x["text"] for x in d["twcs"][:3]] for f, d in p.items()}, indent=1))
