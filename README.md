# Interrogation Compiler

> Treat **every artifact** in a codebase - every file, class, function, method,
> string, constant, dependency, config key, DB field, route - as an **object**,
> then *compile* a controlled stream of interrogation questions against each one.
> Optionally execute those questions with an LLM **engine** (Kimi / GLM via
> Ollama Cloud) to get structured findings.

It's a compiler in the literal sense:

```
codebase ──extract──▶ object graph
                          │
question taxonomy ──┐     │
   (dimensions,     ├─compile─▶ interrogations ──run──▶ findings ──▶ report
    spintax, axes) ─┘   (planner:                (engine:
                         applicability,           Kimi/GLM,
                         weights, sampling,       structured
                         dedup, budget)           JSON verdicts)
```

The point isn't "more questions" - it's a **grammar** that explodes
combinatorially. The built-in taxonomy is **46 dimensions / 175 templates**;
bound to a real codebase's objects and filled from the context **axes**
(industries, companies, languages, architectures, future-tech, scales,
regulations, expert personas…) it yields **hundreds of thousands to billions**
of distinct, object-specific interrogations - and you sample from that space
reproducibly instead of drowning in it.

## Why

When you're vibe-coding a large, forked, multi-version system, every object
deserves the same relentless questions: *Is this the best way? What are the
alternatives? How would another industry do it? Is it changing? Can it be
deleted?* This makes that interrogation **systematic, exhaustive, and
automatable** instead of ad-hoc.

## Install / run

Pure stdlib for the core; the engine reuses this workspace's
`dev_loop/providers.py` (Ollama Cloud). No pip needed to start:

```bash
cd repos/interrogation-compiler
./interrogate dims                 # the 46 dimensions
./interrogate axes                 # the context axes
python3 tests/test_spintax.py && python3 tests/test_compiler.py
```

## The five verbs

```bash
# 1. SPACE - how big is the question space for THIS codebase?
./interrogate space ../bq-entity-resolution

# 2. EXTRACT - the object graph (counts by kind, or full JSONL)
./interrogate extract ../bq-entity-resolution --json objects.jsonl

# 3. COMPILE - generate interrogations, no engine, fully offline & reproducible
./interrogate compile ../bq-entity-resolution -n 8 --seed 0 -o corpus.jsonl
./interrogate compile ../some.py --dims security correctness data   # focus
./interrogate compile ../some.py --tags core security               # by tag

# 4. RUN - compile + execute via the engine, write findings + a ranked report
./interrogate run ../some.py -m kimi -n 4 --budget 40 --threads 4
./interrogate run ../some.py -m glm  --dims security --budget 20 -v
./interrogate run ../some.py -m kimi --kinds function method class --budget 30  # meaty objects only

# 5. IDEATE - let the engine invent NEW dimensions in the taxonomy's own schema
./interrogate ideate -n 6 --focus "data pipelines and streaming" -o new_dims.json
```

`run` writes `*.jsonl` (one record per interrogation, with a `finding`) and a
ranked `*.report.md`. `ideate` output is mergeable straight back into the
grammar (`grammar.load_dimensions(...)` → `grammar.merge(...)`), so the question
bank **self-extends**.

## The taxonomy (the question grammar)

Each **dimension** is one angle of scrutiny carrying spintax **templates**:

| | |
|---|---|
| **quality** | best/over-/under-engineered, idiomatic, production-ready |
| **alternatives** | competing implementations, opposite design decision |
| **history / future** | how it was done, is changing, becomes obsolete |
| **industry / company** | how {INDUSTRY}/{COMPANY} would build it |
| **architecture** | {ARCH} fit, coupling, seams, split/merge |
| **data** | redundant/derivable, normalize, index, source of truth |
| **performance / cost / sustainability** | {PERF}, {COSTAXIS}, energy |
| **security / supply_chain / compliance** | {SECRISK}, provenance, {REG} |
| **testing / correctness / concurrency / failure** | missing {TESTKIND}, races, retries |
| **dependency / versioning / licensing** | remove/replace, forks, license |
| **language / paradigm / ai_native** | rewrite in {LANG}, replace with {AITOOL} |
| **elimination / mutation / extreme / redesign** | delete it, {MUTATION}, at {SCALE} |
| **meta / philosophical / constraints** | question the questions, hidden assumptions |
| …and more - naming, docs, observability, i18n/a11y, dx/ux, ethics, config | |

Spintax syntax in a template:

* `{a|b|c}` - alternatives (sampled or enumerated), nestable.
* `{THING}` - the object's kind, filled by the compiler ("this `{THING}`" →
  "this function" / "this database field").
* `{INDUSTRY}` `{COMPANY}` `{LANG}` `{ARCH}` `{FUTURE}` `{SCALE}` `{SECRISK}` … -
  ALL-CAPS slots filled from the context axes.

A **dimension only fires on the object kinds it declares** (`data` questions hit
DB fields, not bare imports), which is the first lever that keeps the explosion
relevant.

## Controlling the combinatorial explosion

The naïve cartesian product is astronomical (≈10¹¹ as you noted). This compiler
is a **planner**, not a bomb:

- **applicability** - kind-filtered dimensions,
- **weights** - high-signal dimensions/templates favoured when sampling,
- **`--seed`** - reproducible sampling instead of enumeration,
- **dedup** - normalized-question hashing per run,
- **`--budget` / `-n`** - hard caps on total / per-object,
- **`--dims` / `--tags`** - slice to what you care about.

`./interrogate space <path>` prints the real theoretical size for your code, so
you always know what you're sampling from.

## Use the engine (Kimi / GLM)

`run` and `ideate` call `interrogator/engine.py`, which locates
`dev_loop/providers.py` and routes through **Ollama Cloud**:

```bash
./interrogate run ../some.py -m kimi          # kimi-k2.7-code (code-tuned)
./interrogate run ../some.py -m glm           # glm-5.2 (reasoning)
./interrogate run ../some.py -m ollama --model-id qwen3-coder:480b
```

Each interrogation becomes a structured finding:
`{verdict, severity, confidence, rationale, suggestion, alternatives}`. The
report ranks by severity. Point the engine elsewhere with
`INTERROGATOR_ENGINE_DIR=/path/to/dir/with/providers.py`.

> Tip: engine execution is most valuable on **substantial objects** (functions,
> classes, modules, routes) where there's enough to reason about. The compiled
> question **corpus** is itself the primary artifact - you can feed it to any
> tool, not just this engine.

## Separation: the questions are data

The taxonomy is **content, kept out of the code**. It lives under
`interrogator/data/` - axes as plain-text lists, dimensions as themed JSON:

```
interrogator/data/
  axes/         industry.txt company.txt lang.txt scale.txt …   (16 files)
  dimensions/   core.json security.json data.json evolution.json …  (10 groups)
```

`taxonomy.py` is just a loader. You grow the bank by adding **data packs** that
overlay the built-ins - never by editing core:

```bash
./interrogate compile ../app --data-dir my_pack            # built-ins + my_pack
INTERROGATOR_DATA_DIR=my_pack ./interrogate run ../app -m kimi
```

A pack is the same shape (`dimensions/*.json` + `axes/*.txt`); same-key
dimensions and same-name axes override the built-ins, everything else is added.
See [`examples/custom_pack/`](examples/custom_pack) for a worked fintech pack and
[`docs/authoring-questions.md`](docs/authoring-questions.md) for the full schema.

## Extend it

- **Add a pack** - drop `dimensions/*.json` + `axes/*.txt` in a dir, point
  `--data-dir` at it. ([authoring guide](docs/authoring-questions.md))
- **With the engine** - `./interrogate ideate -o pack/dimensions/x.json`
  drafts new dimensions in the exact schema; review and keep.
- **New object sources** - add an extractor in `interrogator/objects.py`
  (there's an optional `codemap` bridge already).

## Examples

Runnable, deterministic demos over a toy target are in
[`examples/`](examples) - offline compile, custom-pack overlay, and a live engine
run, plus committed [sample outputs](examples/sample_outputs). Start there:

```bash
python3 examples/01_compile_offline.py
python3 examples/02_custom_pack.py
python3 examples/03_run_engine.py
```

## Library API

```python
from interrogator import default_grammar, extract, compile, estimate_space

g = default_grammar()
objs = extract("path/to/code")
print(estimate_space(objs, g)["interrogations_with_axes"])   # the big number
for itr in compile(objs, g, sample_per_object=8, seed=0, tags=["security"]):
    print(itr.path, itr.dimension, itr.question)
```

## Layout

```
interrogator/
  spintax.py    # {a|b} + {SLOT} expansion: count / sample / enumerate
  objects.py    # codebase → typed Object graph (Python AST + generic + codemap)
  grammar.py    # Dimension/Template schema, sizing, (de)serialisation
  loader.py     # read/write the grammar from data dirs (multi-dir overlay)
  taxonomy.py   # thin loader → built-in data + INTERROGATOR_DATA_DIR overlay
  data/         # THE question grammar AS DATA: axes/*.txt + dimensions/*.json
  compiler.py   # planner: objects × grammar → interrogations (sampling/dedup/budget)
  engine.py     # run + ideate via dev_loop/providers.py (Kimi/GLM)
  corpus.py     # JSONL/SQLite store + Markdown reports
  cli.py        # space / extract / compile / run / ideate / dims / axes / stats
examples/       # runnable demos + custom_pack + sample_outputs
docs/           # authoring-questions.md
tests/          # spintax + compiler + loader (offline, no engine)
```

See [ATTRIBUTION_AND_PRIOR_ART.md](ATTRIBUTION_AND_PRIOR_ART.md) for combinatorial question-grammar and static-analysis references and clean-room implementation notes.

## Multi-Silo Analog 0-100 Org Brain Pipeline & Ecosystem

`interrogation-compiler` powers the **Interrogatory** silo in the **CodeGraph + DocGraph + Interrogatory -> `org-brain-generator` `v0.8.0` Multi-Silo Org Brain pipeline**, compiling artifact-bound multi-probe interrogatories whose downstream findings calibrate onto continuous `0-100%` (`0-100`) Analog Confidence, Signal Strength, and Contention scales with **`70%` (`70/100`) Default Usable Confidence** (retaining sub-`70%` exploratory signals in the analog manifold with their exact `0-100` score).

- [org-brain-generator](https://github.com/Amarel-Taylor-Scott/org-brain-generator) - MIT pure-stdlib `v0.8.0` Multi-Silo Analog `0-100` Epistemic Org Brain generator (`37+` CLI subcommands, Obsidian vault sync, STDIO + HTTP `/mcp/v1` MCP server).
- [Interactive Playgrounds](https://amarel-taylor-scott.github.io/playgrounds/) - Browser-based continuous `0-100%` Analog Confidence, Signal Strength, and Contention playgrounds.
- [0-100 Analog Confidence & Contention Grader](https://teleionlabs.com/grader) - Calibrate organizational context signals across continuous `0-100` epistemic levels (`70%` Default Usable Confidence).
- [Teleion Labs](https://teleionlabs.com/): Your Org Brain is a combined graph and vector database that supercharges your bots and agents. [One price.](https://teleionlabs.com/pricing) $49 a month. Customer support. 30-day refund, no questions asked. That's it.

MIT licensed.
