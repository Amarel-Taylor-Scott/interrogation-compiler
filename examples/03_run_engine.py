#!/usr/bin/env python3
"""Example 3 — execute interrogations with the Kimi / GLM engine.

    python3 examples/03_run_engine.py            # default model: kimi
    INTERROGATOR_MODEL=glm python3 examples/03_run_engine.py

Compiles a few interrogations on the sample target's functions and runs them
through the engine (dev_loop/providers.py → Ollama Cloud). Skips gracefully with
instructions if no engine key is reachable, so the example is safe to run
anywhere.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from interrogator import default_grammar, extract, compile, corpus
from interrogator import engine

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "sample_target")
MODEL = os.environ.get("INTERROGATOR_MODEL", "kimi")


def main():
    avail = engine.available()
    if not avail.get(MODEL, False):
        print(f"engine '{MODEL}' is not reachable: {avail}")
        print("\nThis example needs the workspace engine (Ollama Cloud key).")
        print("Check with:  python3 dev_loop/providers.py --check")
        print("Or point at it:  INTERROGATOR_ENGINE_DIR=/path/to/dev_loop")
        return

    grammar = default_grammar()
    objs = extract(TARGET)
    itrs = list(compile(objs, grammar, sample_per_object=2, seed=0,
                        kinds=["function", "method"],
                        dims=["correctness", "quality", "performance"],
                        total_budget=6))
    print(f"running {len(itrs)} interrogations on '{MODEL}'…\n")

    records = engine.run_batch([i.to_dict() for i in itrs], objs,
                               provider=MODEL, threads=3)
    for r in records:
        f = r["finding"]
        print(f"  [{f.get('severity','?')}] {r['object_name']} · {r['dimension']}")
        print(f"      Q: {r['question']}")
        print(f"      → {f.get('verdict','')}  (conf {f.get('confidence','?')})")
        if f.get("suggestion"):
            print(f"      ✎ {f['suggestion']}")
        print()

    out = os.path.join(HERE, "sample_outputs", "engine_run.jsonl")
    corpus.write_jsonl(out, records)
    print(f"corpus written to {out}")


if __name__ == "__main__":
    main()
