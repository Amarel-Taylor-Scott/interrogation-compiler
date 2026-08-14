"""Grammar schema — the types the taxonomy is expressed in.

A **Dimension** is one axis of interrogation (quality, security, cost, future…).
It carries spintax **templates**, the object **kinds** it applies to, a weight
(how strongly to favour it when sampling), and tags. A **Grammar** bundles the
dimensions with the context **axes** (industries, companies, languages…) the
templates' ``{SLOT}`` holes pull from.

The taxonomy lives in ``taxonomy.py`` as plain data; this module is just the
shape, plus helpers to count the combinatorial space and to load extra
dimensions from JSON/YAML (so the engine's ``ideate`` output can be merged back).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Mapping, Sequence

from . import spintax


@dataclass(frozen=True)
class Template:
    text: str
    weight: float = 1.0

    def slots(self) -> set[str]:
        return _slots_in(self.text)


@dataclass(frozen=True)
class Dimension:
    key: str
    title: str
    applies_to: tuple[str, ...]          # object kinds, or ("*",) for all
    templates: tuple[Template, ...]
    weight: float = 1.0
    tags: tuple[str, ...] = ()
    group: str = ""                      # themed bucket (also the data filename)

    def applies(self, kind: str) -> bool:
        return "*" in self.applies_to or kind in self.applies_to


@dataclass
class Grammar:
    dimensions: list[Dimension]
    axes: dict[str, list[str]] = field(default_factory=dict)

    # -- lookups ----------------------------------------------------------
    def dims_for(self, kind: str) -> list[Dimension]:
        return [d for d in self.dimensions if d.applies(kind)]

    def by_key(self, key: str) -> Dimension | None:
        return next((d for d in self.dimensions if d.key == key), None)

    # -- sizing -----------------------------------------------------------
    def template_count(self) -> int:
        return sum(len(d.templates) for d in self.dimensions)

    def base_question_count(self) -> int:
        """Distinct questions from spintax alone (slots counted as 1)."""
        return sum(spintax.count(t.text) for d in self.dimensions
                   for t in d.templates)

    def full_space(self) -> int:
        """Distinct questions including slot fills from the axes (the big number)."""
        return sum(spintax.count(t.text, self.axes)
                   for d in self.dimensions for t in d.templates)

    def axis_sizes(self) -> dict[str, int]:
        return {k: len(v) for k, v in self.axes.items()}

    # -- extension --------------------------------------------------------
    def merge(self, dims: Sequence[Dimension]) -> None:
        have = {d.key for d in self.dimensions}
        for d in dims:
            if d.key in have:                      # replace same-key dimension
                self.dimensions = [x for x in self.dimensions if x.key != d.key]
            self.dimensions.append(d)
            have.add(d.key)


def _slots_in(text: str) -> set[str]:
    return {p.name for p in _walk(spintax.parse(text))}


def _walk(node):
    from .spintax import Seq, Alt, Slot
    if isinstance(node, Seq):
        for p in node.parts:
            yield from _walk(p)
    elif isinstance(node, Alt):
        for o in node.options:
            yield from _walk(o)
    elif isinstance(node, Slot):
        yield node


# --- (de)serialisation: lets ideate() output merge back in ---------------

def dimension_from_dict(d: Mapping) -> Dimension:
    return Dimension(
        key=d["key"], title=d.get("title", d["key"]),
        applies_to=tuple(d.get("applies_to", ("*",))),
        templates=tuple(Template(t["text"] if isinstance(t, Mapping) else t,
                                 float(t.get("weight", 1.0)) if isinstance(t, Mapping) else 1.0)
                        for t in d["templates"]),
        weight=float(d.get("weight", 1.0)),
        tags=tuple(d.get("tags", ())),
        group=d.get("group", ""),
    )


def dimension_to_dict(d: Dimension) -> dict:
    out = {"key": d.key, "title": d.title, "applies_to": list(d.applies_to),
           "weight": d.weight, "tags": list(d.tags),
           "templates": [{"text": t.text, "weight": t.weight} for t in d.templates]}
    if d.group:
        out = {"key": d.key, "title": d.title, "group": d.group,
               "applies_to": list(d.applies_to), "weight": d.weight,
               "tags": list(d.tags),
               "templates": [{"text": t.text, "weight": t.weight} for t in d.templates]}
    return out


def load_dimensions(path: str) -> list[Dimension]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    items = data["dimensions"] if isinstance(data, Mapping) else data
    return [dimension_from_dict(d) for d in items]
