"""Spintax + slot expansion — the combinatorial core of the compiler.

A template string mixes two constructs inside braces:

* **Spintax** — ``{a|b|c}`` picks one of the alternatives. Nesting is allowed:
  ``{the {best|optimal} way|a better way}``.
* **Slots** — ``{INDUSTRY}`` (an ALL-CAPS token, no ``|``) is a named hole filled
  from a context axis (a list of values). Unknown slots are left intact.

The same string can be:

* ``count(t)``     — how many distinct expansions exist (the explosion size),
* ``sample(t)``    — one random expansion (seeded RNG → reproducible),
* ``enumerate(t)`` — every expansion, lazily, capped to avoid runaway blowups.

Pipe rule: an alternative group must contain a top-level ``|`` to be spintax; a
brace span with no top-level pipe whose body is ``[A-Z][A-Z0-9_]*`` is a slot.
Anything else in braces is treated as a literal group (recursed into). Dependency
free; this module never imports the rest of the package.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass
from typing import Iterator, Mapping, Sequence

_SLOT_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")


# --- parse tree ----------------------------------------------------------

@dataclass(frozen=True)
class Lit:
    text: str


@dataclass(frozen=True)
class Slot:
    name: str


@dataclass(frozen=True)
class Alt:
    options: tuple["Seq", ...]


@dataclass(frozen=True)
class Seq:
    parts: tuple[object, ...]  # Lit | Slot | Alt


def _split_top(body: str) -> list[str]:
    """Split on top-level ``|`` only (ignore pipes nested in inner braces)."""
    out, depth, cur = [], 0, []
    for ch in body:
        if ch == "{":
            depth += 1
            cur.append(ch)
        elif ch == "}":
            depth -= 1
            cur.append(ch)
        elif ch == "|" and depth == 0:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur))
    return out


def parse(template: str) -> Seq:
    """Parse a template string into a Seq tree."""
    parts: list[object] = []
    i, n, buf = 0, len(template), []

    def flush() -> None:
        if buf:
            parts.append(Lit("".join(buf)))
            buf.clear()

    while i < n:
        ch = template[i]
        if ch == "{":
            # find the matching close brace
            depth, j = 1, i + 1
            while j < n and depth:
                if template[j] == "{":
                    depth += 1
                elif template[j] == "}":
                    depth -= 1
                j += 1
            if depth != 0:               # unbalanced — treat as literal
                buf.append(ch)
                i += 1
                continue
            body = template[i + 1: j - 1]
            flush()
            opts = _split_top(body)
            if len(opts) > 1:
                parts.append(Alt(tuple(parse(o) for o in opts)))
            elif _SLOT_RE.match(body.strip()):
                parts.append(Slot(body.strip()))
            else:                        # single group, just recurse
                parts.append(Alt((parse(body),)))
            i = j
        else:
            buf.append(ch)
            i += 1
    flush()
    return Seq(tuple(parts))


# --- operations over the tree -------------------------------------------

def _slot_values(name: str, ctx: Mapping[str, Sequence[str]]) -> Sequence[str]:
    vals = ctx.get(name)
    return vals if vals else ("{" + name + "}",)   # unknown slot → keep literal


def count(template: str, ctx: Mapping[str, Sequence[str]] | None = None) -> int:
    ctx = ctx or {}
    return _count_seq(parse(template), ctx)


def _count_seq(seq: Seq, ctx: Mapping[str, Sequence[str]]) -> int:
    total = 1
    for p in seq.parts:
        if isinstance(p, Lit):
            continue
        if isinstance(p, Slot):
            total *= max(1, len(_slot_values(p.name, ctx)))
        elif isinstance(p, Alt):
            total *= sum(_count_seq(o, ctx) for o in p.options)
    return total


def sample(template: str, ctx: Mapping[str, Sequence[str]] | None = None,
           rng: random.Random | None = None) -> str:
    ctx = ctx or {}
    rng = rng or random
    return _sample_seq(parse(template), ctx, rng)


def _sample_seq(seq: Seq, ctx: Mapping[str, Sequence[str]],
                rng: random.Random) -> str:
    out = []
    for p in seq.parts:
        if isinstance(p, Lit):
            out.append(p.text)
        elif isinstance(p, Slot):
            out.append(rng.choice(list(_slot_values(p.name, ctx))))
        elif isinstance(p, Alt):
            out.append(_sample_seq(rng.choice(p.options), ctx, rng))
    return "".join(out)


def enumerate_all(template: str, ctx: Mapping[str, Sequence[str]] | None = None,
                  cap: int = 100_000) -> Iterator[str]:
    """Yield every expansion (lexicographic by choice index), capped at ``cap``."""
    ctx = ctx or {}
    seen = 0
    for s in _enum_seq(parse(template), ctx):
        yield s
        seen += 1
        if seen >= cap:
            return


def _enum_seq(seq: Seq, ctx: Mapping[str, Sequence[str]]) -> Iterator[str]:
    if not seq.parts:
        yield ""
        return
    head, rest = seq.parts[0], Seq(seq.parts[1:])
    heads: Iterator[str]
    if isinstance(head, Lit):
        heads = iter((head.text,))
    elif isinstance(head, Slot):
        heads = iter(_slot_values(head.name, ctx))
    else:  # Alt
        heads = (s for o in head.options for s in _enum_seq(o, ctx))
    for h in heads:
        for tail in _enum_seq(rest, ctx):
            yield h + tail


def normalize(text: str) -> str:
    """Canonical form for dedup: collapse whitespace, strip, casefold."""
    return re.sub(r"\s+", " ", text).strip().casefold()
