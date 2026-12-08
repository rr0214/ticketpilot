"""Load kb/ into documents + doc_chunks: one chunk per numbered `##` section, keyed by its citation key.

    python -m agents.knowledge.ingest              # idempotent: unchanged docs are skipped, removed docs deleted
    python -m agents.knowledge.ingest --force      # re-embed everything (e.g. after switching embedder)

Why section chunks and not fixed-size windows: the KB is written so each `##` section stands alone, and golden_v1
labels citations at section level (POL-004§2). A chunk = a citable unit, so retrieval is scored exactly and a
draft's citation points at the exact text a reviewer can check. Sections average ~70 words, well under any
embedder's context, so no section needs splitting.

Each chunk is embedded with a contextual header ("POL-004 Duplicate charge handling: 2. Verify before proposing
a refund"), so a short section like "4. Window" still carries what it is a window *for*. This is the cheap,
deterministic version of contextual retrieval: no LLM call per chunk.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import time
from dataclasses import dataclass
from pathlib import Path

import yaml

from shared import llm
from shared.db import connect

from .embeddings import get_embedder, to_pgvector

KB = llm.ROOT / "kb"
SECTION_RE = re.compile(r"^## (\d+)\.\s+(.+?)\s*$", re.M)


@dataclass
class Chunk:
    citation_key: str
    index: int
    section_title: str      # "Duplicate charge handling: 2. Verify before proposing a refund"
    content: str            # the section text, verbatim (what drafting quotes and a reviewer checks)

    def embed_text(self, doc_key: str) -> str:
        return f"{doc_key} {self.section_title}\n{self.content}"

    @property
    def token_estimate(self) -> int:
        return max(1, len(self.content) // 4)  # ~4 chars per token; exact counts come from the model's usage


@dataclass
class Doc:
    key: str
    meta: dict
    body: str
    path: Path
    chunks: list[Chunk]

    @property
    def sha(self) -> str:
        return hashlib.sha256((yaml.safe_dump(self.meta, sort_keys=True) + self.body).encode()).hexdigest()[:16]


def parse_front_matter(text: str) -> dict:
    """KB front matter is `key: value` lines (titles may contain colons, so not strict YAML). Same rules as
    scripts/validate_kb.py: split on the first colon, `[a, b]` is a list, `# ...` after a value is a comment."""
    meta: dict = {}
    for line in text.splitlines():
        k, _, v = line.partition(":")
        v = re.sub(r"\s+#.*$", "", v).strip().strip('"')
        if v.startswith("[") and v.endswith("]"):
            v = [x.strip() for x in v[1:-1].split(",") if x.strip()]
        meta[k.strip()] = v
    return meta


def parse_doc(path: Path) -> Doc:
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", path.read_text(), re.S)
    if not m:
        raise ValueError(f"{path}: missing front matter")
    meta, body = parse_front_matter(m.group(1)), m.group(2)
    title = meta["title"]
    heads = list(SECTION_RE.finditer(body))
    chunks = []
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(body)
        text = body[h.end():end].strip()
        chunks.append(Chunk(f"{meta['id']}§{h.group(1)}", i, f"{title}: {h.group(1)}. {h.group(2)}", text))
    return Doc(meta["id"], meta, body, path, chunks)


def load_kb(root: Path = KB) -> list[Doc]:
    return [parse_doc(p) for p in sorted(root.rglob("*.md")) if p.name not in ("README.md", "COVERAGE.md")]


def ingest(force: bool = False, cfg: dict | None = None) -> dict:
    cfg = cfg or llm.model_config("knowledge")
    e = cfg["embedding"]
    embedder = get_embedder(e["provider"], e["dimensions"], e.get("voyage_model", "voyage-3.5"))
    docs = load_kb()
    stats = {"docs": len(docs), "chunks": sum(len(d.chunks) for d in docs), "embedded": 0, "skipped": 0,
             "deleted": 0, "embedder": embedder.name}
    t0 = time.perf_counter()
    with connect() as conn:
        existing = dict(conn.execute(
            "select d.doc_key, d.content_sha || '|' || coalesce(min(c.embedding_model), '') from documents d "
            "left join doc_chunks c on c.document_id = d.id where d.doc_key is not null group by d.doc_key, d.content_sha"
        ).fetchall())
        for d in docs:
            if not force and existing.get(d.key) == f"{d.sha}|{embedder.name}":
                stats["skipped"] += 1
                continue
            vecs = embedder.embed_documents([c.embed_text(d.key) for c in d.chunks])
            m = d.meta
            doc_id = conn.execute(
                """insert into documents (slug, title, doc_type, version, content, doc_key, status, superseded_by,
                                          audience, source_path, content_sha, updated_at)
                   values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s, now())
                   on conflict (doc_key) do update set slug = excluded.slug, title = excluded.title,
                     doc_type = excluded.doc_type, version = excluded.version, content = excluded.content,
                     status = excluded.status, superseded_by = excluded.superseded_by, audience = excluded.audience,
                     source_path = excluded.source_path, content_sha = excluded.content_sha, updated_at = now()
                   returning id""",
                (d.path.stem.lower(), m["title"], m["type"], int(m.get("version", 1)), d.body, d.key,
                 m.get("status", "current"), m.get("superseded_by"), m.get("audience", "customer"),
                 str(d.path.relative_to(llm.ROOT)), d.sha),
            ).fetchone()[0]
            conn.execute("delete from doc_chunks where document_id = %s", (doc_id,))
            for c, v in zip(d.chunks, vecs):
                conn.execute(
                    """insert into doc_chunks (document_id, chunk_index, content, token_count, citation_key,
                                               section_title, embedding, embedding_model)
                       values (%s,%s,%s,%s,%s,%s,%s::vector,%s)""",
                    (doc_id, c.index, c.content, c.token_estimate, c.citation_key, c.section_title,
                     to_pgvector(v), embedder.name),
                )
            stats["embedded"] += 1
        keys = [d.key for d in docs]
        stats["deleted"] = conn.execute(
            "delete from documents where doc_key is not null and doc_key <> all(%s)", (keys,)).rowcount
    stats["seconds"] = round(time.perf_counter() - t0, 2)
    return stats


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="re-embed every doc")
    print(ingest(force=ap.parse_args().force))


if __name__ == "__main__":
    main()
