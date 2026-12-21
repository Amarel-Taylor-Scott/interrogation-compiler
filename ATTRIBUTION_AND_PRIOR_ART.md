# Attribution and Prior Art

`interrogation-compiler` (`interrogator`) is a clean-room, zero-dependency Python standard-library core implementation released under the [MIT License](LICENSE). No third-party source code is copied or vendored.

## Foundational Concepts and Literature

1. **Context-Free Template Grammars and Spintax Expansion:**
   Nested choice-expansion (`{a|b|c}`) and typed slot substitution (`{THING}`, `{ARCH}`, `{SCALE}`) follow classic context-free production grammar principles (John Backus, *ICES*, 1959; Noam Chomsky, *"Three models for the description of language"*, *IRE Transactions on Information Theory*, 1956).
2. **Combinatorial Multi-Factor Software Testing:**
   D. Richard Kuhn, Dolores R. Wallace, and Albert M. Gallo, *"Software Fault Interactions and Implications for Software Testing"*, *IEEE Transactions on Software Engineering*, 30(6), 418-421 (2004), motivating bounded reproducible sampling across high-dimensional artifact-by-context spaces.
3. **Static Abstract Syntax Tree (AST) Artifact Extraction:**
   Typed Python code-artifact extraction (`module`, `class`, `function`, `method`, `constant`, `dependency`) relies directly on Python's standard-library `ast` module without importing or executing analyzed targets.

## Clean-Room Implementation Scope

All spintax parsers (`interrogator/spintax.py`), object extractors (`interrogator/objects.py`), grammar schemas and multi-directory overlay loaders (`interrogator/grammar.py`, `interrogator/loader.py`, `interrogator/taxonomy.py`), question taxonomy files (`interrogator/data/`), deterministic planners (`interrogator/compiler.py`), corpus stores (`interrogator/corpus.py`), CLI entry points (`interrogator/cli.py`), and unit tests (`tests/`) were authored from scratch in pure Python standard library.
