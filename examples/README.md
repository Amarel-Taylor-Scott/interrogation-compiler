# Examples

Self-contained, runnable demos. They use `sample_target/` (a tiny e-commerce
module) so they're deterministic and safe to run anywhere.

| File | What it shows | Engine? |
|---|---|---|
| [`01_compile_offline.py`](01_compile_offline.py) | Extract objects, size the question space, compile a reproducible sample. | no |
| [`02_custom_pack.py`](02_custom_pack.py) | Extend the taxonomy with [`custom_pack/`](custom_pack) (new `fintech` dimensions + `MONEYRISK` axis) via the overlay — no core edits. | no |
| [`03_run_engine.py`](03_run_engine.py) | Execute interrogations through the Kimi/GLM engine into structured findings. Skips gracefully if no engine key. | yes |

```bash
python3 examples/01_compile_offline.py
python3 examples/02_custom_pack.py
python3 examples/03_run_engine.py            # or: INTERROGATOR_MODEL=glm python3 …
```

The same things from the CLI:

```bash
./interrogate space   examples/sample_target
./interrogate compile examples/sample_target --kinds function method class -n 3
./interrogate compile examples/sample_target --data-dir examples/custom_pack --dims money_safety settlement
./interrogate run     examples/sample_target --data-dir examples/custom_pack -m kimi --budget 8
```

## `custom_pack/` — the shape of a user pack

```
custom_pack/
  dimensions/
    fintech.json     # {"dimensions":[ {key,title,group,applies_to,weight,tags,templates:[...]} ]}
  axes/
    moneyrisk.txt    # one value per line; filename (UPPERCASED) → {MONEYRISK} slot
```

Drop a pack like this anywhere and point any command at it with `--data-dir`
(repeatable), or export `INTERROGATOR_DATA_DIR=path`. Same-key dimensions and
same-name axes override the built-ins; everything else is added. See
[`../docs/authoring-questions.md`](../docs/authoring-questions.md) for the full
schema.

## `sample_outputs/`

Committed so you can see results without running anything:

- [`compiled_questions.txt`](sample_outputs/compiled_questions.txt) — output of example 1.
- [`sample_report.md`](sample_outputs/sample_report.md) — a real engine report over the sample target (Kimi).
- `engine_run.jsonl` — the raw findings behind that report.
