"""The question grammar — loaded from data, not hard-coded.

The taxonomy is *content*, kept separate from the engine: 46 dimensions across
themed JSON files in ``data/dimensions/`` and the context axes (industries,
companies, languages, …) as plain-text lists in ``data/axes/``. This module just
points the loader at the packaged data directory and re-exports the result under
the historical names so the rest of the package (and your code) is unchanged.

Extend the bank WITHOUT editing the built-ins, three ways — each overlays the
defaults (same axis name / dimension key wins):

* ``default_grammar("path/to/your/pack")``    — programmatic,
* ``INTERROGATOR_DATA_DIR=/path/to/pack``      — environment (``os.pathsep``-joined),
* ``interrogate <cmd> --data-dir path/to/pack`` — CLI.

See ``examples/custom_pack/`` for the data-file shape and ``write_grammar`` in
``loader.py`` to dump a grammar back out to disk.
"""

from __future__ import annotations

import os

from .grammar import Grammar
from .loader import load_grammar

BUILTIN_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def default_grammar(*extra_dirs: str) -> Grammar:
    """Built-in grammar, overlaid by ``INTERROGATOR_DATA_DIR`` then ``extra_dirs``."""
    dirs = [BUILTIN_DATA_DIR]
    env = os.environ.get("INTERROGATOR_DATA_DIR")
    if env:
        dirs.extend(p for p in env.split(os.pathsep) if p)
    dirs.extend(extra_dirs)
    g = load_grammar(*dirs)
    if not g.dimensions:
        raise RuntimeError(
            f"no dimensions loaded — is the data dir present? ({BUILTIN_DATA_DIR})")
    return g


# Historical names: a snapshot of the built-in grammar at import time.
_g = default_grammar()
DIMENSIONS = _g.dimensions
AXES = _g.axes
GROUPS = sorted({d.group for d in DIMENSIONS if d.group})
