#!/usr/bin/env python3
"""Example 2 — extend the taxonomy with a custom data pack (no core edits).

    python3 examples/02_custom_pack.py

Loads the built-in grammar overlaid with ``custom_pack/`` — which adds a
``fintech`` group (money_safety, settlement) and a new ``MONEYRISK`` axis — then
compiles only those new dimensions against the sample target. This is the same
mechanism the CLI exposes as ``--data-dir custom_pack`` and the environment
exposes as ``INTERROGATOR_DATA_DIR``.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from interrogator import default_grammar, extract, compile

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "sample_target")
PACK = os.path.join(HERE, "custom_pack")


def main():
    base = default_grammar()
    grammar = default_grammar(PACK)          # built-ins + your pack
    added = [d.key for d in grammar.dimensions if base.by_key(d.key) is None]
    new_axes = [a for a in grammar.axes if a not in base.axes]

    print(f"built-in dimensions: {len(base.dimensions)}")
    print(f"with custom pack:    {len(grammar.dimensions)}  "
          f"(added: {', '.join(added)})")
    print(f"added axes:          {', '.join(new_axes)}\n")

    objs = extract(TARGET)
    print("interrogations from the custom 'fintech' dimensions only:\n")
    for itr in compile(objs, grammar, sample_per_object=4, seed=1,
                       dims=["money_safety", "settlement"]):
        print(f"  [{itr.object_kind}] {itr.object_name}  ·  {itr.dimension}")
        print(f"      {itr.question}")


if __name__ == "__main__":
    main()
