"""Corpus — persist compiled interrogations and engine findings, emit reports.

Storage is plain JSONL (one record per line) so the corpus stays greppable,
diffable, and streamable; a tiny SQLite option is provided for when you want to
query millions of rows. Reports are Markdown: a run summary plus findings ranked
by severity.
"""

from __future__ import annotations

import json
import os
import sqlite3
from typing import Iterable, Iterator

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3,
                  "info": 4, "none": 5, "": 6}


def write_jsonl(path: str, records: Iterable[dict]) -> int:
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    n = 0
    with open(path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
    return n


def append_jsonl(path: str, record: dict) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_jsonl(path: str) -> Iterator[dict]:
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


# --- SQLite (optional, for large corpora) --------------------------------

def to_sqlite(records: Iterable[dict], db_path: str, table: str = "interrogations") -> int:
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute(f"CREATE TABLE IF NOT EXISTS {table} ("
                "id TEXT PRIMARY KEY, object_id TEXT, object_kind TEXT, "
                "object_name TEXT, path TEXT, line INTEGER, dimension TEXT, "
                "question TEXT, tags TEXT)")
    n = 0
    for r in records:
        cur.execute(f"INSERT OR IGNORE INTO {table} VALUES (?,?,?,?,?,?,?,?,?)",
                    (r.get("id"), r.get("object_id"), r.get("object_kind"),
                     r.get("object_name"), r.get("path"), r.get("line"),
                     r.get("dimension"), r.get("question"),
                     ",".join(r.get("tags", []))))
        n += 1
    conn.commit()
    conn.close()
    return n


# --- stats + reports -----------------------------------------------------

def stats(records: Iterable[dict]) -> dict:
    by_dim: dict[str, int] = {}
    by_kind: dict[str, int] = {}
    by_sev: dict[str, int] = {}
    total = 0
    for r in records:
        total += 1
        by_dim[r.get("dimension", "?")] = by_dim.get(r.get("dimension", "?"), 0) + 1
        by_kind[r.get("object_kind", "?")] = by_kind.get(r.get("object_kind", "?"), 0) + 1
        sev = (r.get("finding") or {}).get("severity") if isinstance(r.get("finding"), dict) else r.get("severity")
        if sev:
            by_sev[sev] = by_sev.get(sev, 0) + 1
    return {"total": total,
            "by_dimension": dict(sorted(by_dim.items(), key=lambda kv: -kv[1])),
            "by_object_kind": dict(sorted(by_kind.items(), key=lambda kv: -kv[1])),
            "by_severity": dict(sorted(by_sev.items(),
                                       key=lambda kv: SEVERITY_ORDER.get(kv[0], 9)))}


def report_markdown(records: list[dict], *, title: str = "Interrogation report",
                    top: int = 50) -> str:
    findings = []
    for r in records:
        f = r.get("finding") if isinstance(r.get("finding"), dict) else None
        if f:
            findings.append((r, f))
    findings.sort(key=lambda rf: (SEVERITY_ORDER.get(rf[1].get("severity", ""), 9),
                                  -float(rf[1].get("confidence", 0) or 0)))
    s = stats(records)
    out = [f"# {title}", ""]
    out.append(f"- interrogations: **{s['total']}**  ·  with findings: "
               f"**{len(findings)}**")
    if s["by_severity"]:
        sev = "  ·  ".join(f"{k}: {v}" for k, v in s["by_severity"].items())
        out.append(f"- severity: {sev}")
    out.append("")
    out.append("## Top findings")
    out.append("")
    for r, f in findings[:top]:
        sev = f.get("severity", "?")
        loc = f"{r.get('path')}:{r.get('line')}"
        out.append(f"### [{sev}] {r.get('object_name')} — {r.get('dimension')}")
        out.append(f"`{loc}`  ·  _{r.get('question')}_")
        out.append("")
        if f.get("verdict"):
            out.append(f"**{f.get('verdict')}** "
                       f"(confidence {f.get('confidence', '?')})")
        if f.get("rationale"):
            out.append(f"\n{f.get('rationale')}")
        if f.get("suggestion"):
            out.append(f"\n→ **Suggestion:** {f.get('suggestion')}")
        out.append("")
    return "\n".join(out)
