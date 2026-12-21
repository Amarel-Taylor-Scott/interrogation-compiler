---
name: interrogation-compiler
description: Pure-stdlib combinatorial question compiler mapping typed codebase artifacts across a 46-dimension spintax taxonomy and 16 context axes into seed-reproducible interrogatories.
---

# interrogation-compiler

Extract typed artifacts (`module`, `class`, `function`, `method`, `constant`, `dependency`, `config_key`, `db_field`, `route`) from a codebase and compile seed-reproducible, budget-bounded streams of architectural, security, data, and domain interrogatories across 46 dimensions, 175 spintax templates, and 16 context axes.

## CLI & Python Quickstart

```bash
interrogate dims
interrogate space ./src
interrogate extract ./src --json /tmp/objects.jsonl
interrogate compile ./src -n 8 --seed 0 --dims security correctness data -o /tmp/corpus.jsonl
```

```python
from interrogator import compile, default_grammar, estimate_space, extract

grammar = default_grammar()
objs = extract("path/to/code")
space = estimate_space(objs, grammar)
questions = list(compile(objs, grammar, sample_per_object=6, seed=0, tags=["security"]))
```

## CodeGraph + DocGraph + Interrogatory -> org-brain-generator v0.8.0 Multi-Silo Pipeline

- `interrogation-compiler` generates the **Interrogatory** silo alongside **CodeGraph** (`TaedriCodeGraph`, `codemap`) and **DocGraph** (`mdextract`, `hybrid-graph-mapper`) extractors feeding `org-brain-generator` `v0.8.0` Multi-Silo Org Brain workspaces.
- Compiled interrogatories probe latent assumptions, ownership handoffs, failure modes, and cross-silo divergences; answered or audited findings map onto continuous `0-100%` (`0-100`) Analog Confidence, Signal Strength, and Contention levels (`round(100.0 * confidence, 1)`).
- Downstream Multi-Silo Org Brain retrieval applies **`70%` (`70/100`) Default Usable Confidence** (`default_usable_confidence_0_100 = 70`), surfacing grounded signals at or above `70%` by default while retaining sub-`70%` exploratory hypotheses in the analog manifold with their exact `0-100` score rather than discarding them through binary gates.

## Guardrails

- Keep core object extraction, spintax expansion, and question compilation strictly zero-dependency Python standard library and seed-deterministic (`--seed`).
- Route any optional remote execution strictly through cloud or edge inference providers; never depend on local Ollama daemons.
