"""Engine binding — run interrogations (and ideate new ones) via Kimi / GLM.

The "engine" is the multi-model harness already in this workspace
(``dev_loop/providers.py`` → Ollama Cloud). This module locates that seam,
imports it, and uses ``providers.complete`` for two jobs:

* **interrogate(obj, question)** — ask the model the question *about a concrete
  object* and get back a structured finding (verdict / severity / suggestion).
* **ideate(grammar, n)** — ask the model to invent *new* dimensions and spintax
  templates in the taxonomy's own JSON schema, so the question bank self-extends.

Set ``INTERROGATOR_ENGINE_DIR`` to point at a different ``providers.py``; else we
walk up to find ``dev_loop/`` or fall back to the workspace default. Provider
selection (``kimi`` / ``glm`` / any Ollama id) and the API key are handled by
``providers`` exactly as the rest of the workspace does.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import Iterable, Sequence

from .grammar import Grammar, Dimension, dimension_to_dict, dimension_from_dict
from .objects import Object


# --- locate + load the providers seam ------------------------------------

def _engine_dir() -> str | None:
    env = os.environ.get("INTERROGATOR_ENGINE_DIR")
    if env and os.path.exists(os.path.join(env, "providers.py")):
        return env
    cur = os.path.dirname(os.path.abspath(__file__))
    for _ in range(8):
        cand = os.path.join(cur, "dev_loop")
        if os.path.exists(os.path.join(cand, "providers.py")):
            return cand
        nxt = os.path.dirname(cur)
        if nxt == cur:
            break
        cur = nxt
    default = os.path.expanduser("~/code_projects/dev_loop")
    return default if os.path.exists(os.path.join(default, "providers.py")) else None


_providers = None


def providers():
    """Import and cache the workspace ``providers`` module."""
    global _providers
    if _providers is not None:
        return _providers
    d = _engine_dir()
    if not d:
        raise RuntimeError(
            "engine not found — set INTERROGATOR_ENGINE_DIR to the dir holding "
            "dev_loop/providers.py")
    spec = importlib.util.spec_from_file_location(
        "interrogator_providers", os.path.join(d, "providers.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)  # type: ignore
    _providers = mod
    return mod


def available() -> dict:
    try:
        return providers().available()
    except Exception as e:  # noqa: BLE001
        return {"_error": str(e)}


# --- robust JSON extraction ----------------------------------------------

def _extract_json(text: str):
    text = (text or "").strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # fall back to the outermost {...} or [...] span
    for open_c, close_c in (("{", "}"), ("[", "]")):
        i, j = text.find(open_c), text.rfind(close_c)
        if 0 <= i < j:
            try:
                return json.loads(text[i:j + 1])
            except json.JSONDecodeError:
                continue
    return None


# --- interrogate one object ----------------------------------------------

_FINDING_SYS = (
    "You are a precise, senior software reviewer. You will be shown one code "
    "artifact and ONE interrogation question about it. Answer ONLY about the "
    "artifact shown. Respond with strict JSON (no prose, no fences) of the form:\n"
    '{"verdict": "<=12 word answer", "severity": '
    '"critical|high|medium|low|info|none", "confidence": 0.0-1.0, '
    '"rationale": "2-4 sentences grounded in the snippet", '
    '"suggestion": "concrete next step or empty", '
    '"alternatives": ["short option", ...]}\n'
    "severity reflects how much acting on this would improve the system. Be "
    "honest: most things are 'low' or 'info'. Do not invent issues."
)


def _finding_prompt(obj: Object, question: str) -> str:
    snippet = (obj.snippet or "").strip()
    return (f"Artifact: {obj.kind} `{obj.name}`  ({obj.path}:{obj.line}, "
            f"{obj.lang or 'text'})\n\n```\n{snippet}\n```\n\n"
            f"Question: {question}")


def interrogate(obj: Object, question: str, *, provider: str = "kimi",
                model: str | None = None,
                max_tokens: int = int(__import__("os").environ.get("LLM_MAX_TOKENS", "131072"))) -> dict:
    """Return a structured finding dict (best-effort; never raises on bad JSON)."""
    msgs = [{"role": "system", "content": _FINDING_SYS},
            {"role": "user", "content": _finding_prompt(obj, question)}]
    try:
        res = providers().complete(provider, msgs, model=model,
                                   max_tokens=max_tokens, temperature=0.0)
        content = (res["message"].get("content")
                   or res["message"].get("reasoning") or "")
    except Exception as e:  # noqa: BLE001
        return {"verdict": "engine error", "severity": "none", "confidence": 0,
                "rationale": str(e)[:200], "suggestion": "", "_error": True}
    parsed = _extract_json(content)
    if not isinstance(parsed, dict):
        return {"verdict": "", "severity": "info", "confidence": 0.0,
                "rationale": content.strip()[:400], "suggestion": "",
                "_unparsed": True}
    parsed.setdefault("severity", "info")
    parsed.setdefault("confidence", 0.0)
    return parsed


# --- batch runner --------------------------------------------------------

def run_batch(interrogations: Sequence[dict], objects: Iterable[Object], *,
              provider: str = "kimi", model: str | None = None,
              threads: int = 4, on_done=None) -> list[dict]:
    """Execute compiled interrogations, attaching a 'finding' to each record."""
    by_id = {o.id: o for o in objects}

    def work(rec: dict) -> dict:
        obj = by_id.get(rec["object_id"])
        if obj is None:
            obj = Object(rec.get("object_kind", "file"), rec.get("object_name", "?"),
                         rec.get("path", "?"), rec.get("line", 0))
        rec = dict(rec)
        rec["finding"] = interrogate(obj, rec["question"], provider=provider,
                                     model=model)
        if on_done:
            on_done(rec)
        return rec

    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=max(1, threads)) as ex:
        for rec in ex.map(work, interrogations):
            results.append(rec)
    return results


# --- ideate: grow the taxonomy with the engine ---------------------------

_IDEATE_SYS = (
    "You are designing a taxonomy of code-interrogation questions. Each "
    "'dimension' is one angle of scrutiny with spintax question templates. "
    "Spintax uses {a|b|c} for alternatives and {THING} for the artifact's kind "
    "(e.g. 'this {THING}'). ALL-CAPS slots like {INDUSTRY} {COMPANY} {LANG} "
    "{ARCH} {FUTURE} {SCALE} {SECRISK} draw from context axes.\n"
    "Return STRICT JSON: {\"dimensions\": [{\"key\": \"snake_case\", "
    "\"title\": \"...\", \"applies_to\": [\"function\",\"class\",...] or "
    "[\"*\"], \"weight\": 1.0, \"tags\": [...], \"templates\": [{\"text\": "
    "\"...spintax...\", \"weight\": 1.0}]}]}. Invent genuinely NEW angles not "
    "already present. No prose, no fences."
)


def ideate(grammar: Grammar, *, n: int = 5, focus: str = "",
           provider: str = "kimi", model: str | None = None,
           max_tokens: int = int(__import__("os").environ.get("LLM_MAX_TOKENS", "131072"))) -> list[Dimension]:
    """Ask the engine for ``n`` new dimensions in the taxonomy schema."""
    existing = ", ".join(d.key for d in grammar.dimensions)
    kinds = sorted({k for d in grammar.dimensions for k in d.applies_to})
    user = (f"Existing dimension keys (do NOT duplicate): {existing}\n"
            f"Valid object kinds for applies_to: {', '.join(kinds)}\n"
            f"Available axis slots: {', '.join(grammar.axes)}\n"
            + (f"Focus the new dimensions on: {focus}\n" if focus else "")
            + f"Propose {n} new dimensions, each with 4-8 spintax templates.")
    msgs = [{"role": "system", "content": _IDEATE_SYS},
            {"role": "user", "content": user}]
    res = providers().complete(provider, msgs, model=model,
                               max_tokens=max_tokens, temperature=0.7)
    content = res["message"].get("content") or res["message"].get("reasoning") or ""
    parsed = _extract_json(content)
    if not isinstance(parsed, dict):
        return []
    have = {d.key for d in grammar.dimensions}
    out = []
    for d in parsed.get("dimensions", []):
        try:
            dim = dimension_from_dict(d)
        except (KeyError, TypeError):
            continue
        if dim.key not in have and dim.templates:
            out.append(dim)
            have.add(dim.key)
    return out
