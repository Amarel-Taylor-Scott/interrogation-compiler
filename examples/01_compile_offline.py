#!/usr/bin/env python3
"""Example 1 — compile interrogations offline (no engine, fully reproducible).

    python3 examples/01_compile_offline.py

Extracts the toy ``sample_target/`` codebase, reports the theoretical question
space, then prints a deterministic sample of interrogations bound to its
functions, methods, and classes. Nothing leaves the machine.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from interrogator import default_grammar, extract, compile, estimate_space

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "sample_target")


def main():
    grammar = default_grammar()
    objs = extract(TARGET)
    est = estimate_space(objs, grammar)

    print(f"target: {TARGET}")
    print(f"objects extracted: {est['objects']}  "
          f"({', '.join(f'{k}:{v}' for k, v in objs_by_kind(objs).items())})")
    print(f"theoretical interrogation space (with axes): "
          f"{est['interrogations_with_axes']:,}\n")

    print("a reproducible sample (seed=0), substantial objects only:\n")
    for itr in compile(objs, grammar, sample_per_object=3, seed=0,
                       kinds=["function", "method", "class"]):
        print(f"  [{itr.object_kind}] {itr.object_name}  ·  {itr.dimension}")
        print(f"      {itr.question}")


def objs_by_kind(objs):
    h = {}
    for o in objs:
        h[o.kind] = h.get(o.kind, 0) + 1
    return dict(sorted(h.items(), key=lambda kv: -kv[1]))


if __name__ == "__main__":
    main()
