"""The compiler — bind objects × grammar × axes → concrete interrogations.

This is the planner that turns the (astronomical) theoretical space into a
*controlled* stream of questions. The knobs that tame the explosion:

* **Applicability** — a dimension only fires on object kinds it declares.
* **Weighting** — dimensions and templates carry weights; sampling favours the
  high-signal ones.
* **Sampling + seed** — ``sample_per_object`` draws a diverse, *reproducible*
  subset instead of enumerating everything.
* **Dedup** — normalized-question hashing drops collisions within a run.
* **Budget** — ``total_budget`` caps the whole run regardless of object count.

``estimate_space`` reports the real theoretical size for a given codebase (the
"150 billion" number, but computed from *your* objects and axes) so you can see
what you're sampling from.
"""

from __future__ import annotations

import hashlib
import random
import re
from dataclasses import dataclass, asdict
from typing import Iterable, Iterator

from . import spintax
from .grammar import Grammar, Dimension, Template
from .objects import Object

# Human-readable noun for each object kind → fills the {THING} slot.
THING_LABEL = {
    "file": "file", "module": "module", "package": "package", "class": "class",
    "function": "function", "method": "method", "variable": "variable",
    "constant": "constant", "string": "string literal", "import": "import",
    "dependency": "dependency", "config": "config file",
    "config_key": "config setting", "env_var": "environment variable",
    "api_route": "API endpoint", "query": "query", "regex": "regular expression",
    "schema": "schema", "db_field": "database field", "db_record": "database record",
    "table": "table", "service": "service", "component": "component",
    "prompt": "prompt", "pipeline": "pipeline", "test": "test", "comment": "comment",
    "type": "type", "relationship": "relationship",
}


@dataclass
class Interrogation:
    object_id: str
    object_kind: str
    object_name: str
    path: str
    line: int
    dimension: str
    dimension_title: str
    question: str
    tags: tuple[str, ...] = ()
    id: str = ""

    def __post_init__(self) -> None:
        if not self.id:
            raw = f"{self.object_id}|{spintax.normalize(self.question)}"
            self.id = hashlib.sha1(raw.encode()).hexdigest()[:12]

    def to_dict(self) -> dict:
        d = asdict(self)
        d["tags"] = list(self.tags)
        return d


_A_BEFORE_VOWEL = re.compile(r"\b([Aa])n?\s+(?=[bcdfghjklmnpqrstvwxyz])", re.I)
_AN_BEFORE_CONS = re.compile(r"\b([Aa])\s+(?=[aeiou])", re.I)


def _fix_articles(text: str) -> str:
    """Repair a/an agreement broken by slot fills (e.g. 'a older' -> 'an older').

    Conservative and vocabulary-bound; good enough for the controlled axis words.
    """
    text = re.sub(r"\b([Aa])n\s+(?=[bcdfghjklmnpqrstvwxyz])", r"\1 ", text)
    text = re.sub(r"\b([Aa])\s+(?=[aeiou])", r"\1n ", text)
    return text


def _ctx_for(obj: Object, grammar: Grammar) -> dict[str, list[str]]:
    ctx = dict(grammar.axes)
    ctx["THING"] = [THING_LABEL.get(obj.kind, obj.kind)]
    return ctx


def _select(grammar: Grammar, obj: Object, *, dims: set[str] | None,
            tags: set[str] | None) -> list[tuple[Dimension, Template, float]]:
    """Applicable (dimension, template, weight) triples for an object."""
    out = []
    for d in grammar.dims_for(obj.kind):
        if dims and d.key not in dims:
            continue
        if tags and not (set(d.tags) & tags):
            continue
        for t in d.templates:
            out.append((d, t, d.weight * t.weight))
    return out


def compile_object(obj: Object, grammar: Grammar, *, n: int,
                   rng: random.Random, dims: set[str] | None = None,
                   tags: set[str] | None = None,
                   seen: set[str] | None = None) -> list[Interrogation]:
    """Sample up to ``n`` deduped interrogations for a single object."""
    triples = _select(grammar, obj, dims=dims, tags=tags)
    if not triples:
        return []
    ctx = _ctx_for(obj, grammar)
    weights = [w for _, _, w in triples]
    seen = seen if seen is not None else set()
    out: list[Interrogation] = []
    # Oversample then dedup — slot-filled templates collapse a lot.
    attempts, max_attempts = 0, n * 8 + 16
    while len(out) < n and attempts < max_attempts:
        attempts += 1
        d, t, _ = rng.choices(triples, weights=weights, k=1)[0]
        q = _fix_articles(spintax.sample(t.text, ctx, rng).strip())
        key = spintax.normalize(q)
        if key in seen:
            continue
        seen.add(key)
        out.append(Interrogation(
            obj.id, obj.kind, obj.name, obj.path, obj.line, d.key, d.title, q,
            tuple(d.tags)))
    return out


def compile(objs: Iterable[Object], grammar: Grammar, *,
            sample_per_object: int = 8, total_budget: int | None = None,
            seed: int = 0, dims: Iterable[str] | None = None,
            tags: Iterable[str] | None = None,
            kinds: Iterable[str] | None = None) -> Iterator[Interrogation]:
    """Stream interrogations across all objects under the given controls."""
    rng = random.Random(seed)
    dimset = set(dims) if dims else None
    tagset = set(tags) if tags else None
    kindset = set(kinds) if kinds else None
    emitted = 0
    for obj in objs:
        if kindset and obj.kind not in kindset:
            continue
        if total_budget is not None and emitted >= total_budget:
            return
        n = sample_per_object
        if total_budget is not None:
            n = min(n, total_budget - emitted)
        for itr in compile_object(obj, grammar, n=n, rng=rng, dims=dimset,
                                  tags=tagset):
            yield itr
            emitted += 1
            if total_budget is not None and emitted >= total_budget:
                return


def estimate_space(objs: list[Object], grammar: Grammar) -> dict:
    """Theoretical interrogation space for this codebase (no sampling)."""
    base = full = 0
    per_kind: dict[str, int] = {}
    for obj in objs:
        ctx = _ctx_for(obj, grammar)
        for d in grammar.dims_for(obj.kind):
            for t in d.templates:
                b = spintax.count(t.text)               # spintax only
                f = spintax.count(t.text, ctx)           # + axis fills
                base += b
                full += f
                per_kind[obj.kind] = per_kind.get(obj.kind, 0) + f
    return {
        "objects": len(objs),
        "dimensions": len(grammar.dimensions),
        "templates": grammar.template_count(),
        "base_questions_per_template_space": grammar.base_question_count(),
        "interrogations_spintax_only": base,
        "interrogations_with_axes": full,
        "by_object_kind": dict(sorted(per_kind.items(), key=lambda kv: -kv[1])),
        "axis_sizes": grammar.axis_sizes(),
    }
