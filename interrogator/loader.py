"""Load the question grammar from data files — content, separated from code.

The taxonomy lives under a data directory, not in Python:

    <data_dir>/
      axes/
        industry.txt        # one value per line; '#' comments ignored
        company.txt         # filename (UPPERCASED) is the {SLOT} name
        ...
      dimensions/
        core.json           # {"dimensions": [ {key,title,group,applies_to,
        security.json       #                   weight,tags,templates:[...]} ]}
        ...

``load_grammar(dir_a, dir_b, …)`` reads each directory in order and **overlays**
later ones onto earlier ones: an axis file with the same name replaces the axis;
a dimension with the same ``key`` replaces the dimension. That's how a user pack
(``--data-dir``) extends or overrides the built-ins without editing them.
"""

from __future__ import annotations

import glob
import json
import os

from .grammar import Grammar, dimension_from_dict


def read_axes(data_dir: str) -> dict[str, list[str]]:
    axes: dict[str, list[str]] = {}
    adir = os.path.join(data_dir, "axes")
    if os.path.isdir(adir):
        for fp in sorted(glob.glob(os.path.join(adir, "*.txt"))):
            name = os.path.splitext(os.path.basename(fp))[0].upper()
            with open(fp, "r", encoding="utf-8") as f:
                vals = [ln.strip() for ln in f
                        if ln.strip() and not ln.lstrip().startswith("#")]
            if vals:
                axes[name] = vals
    # Optional single-file form: axes.json -> {"INDUSTRY": [...], ...}
    single = os.path.join(data_dir, "axes.json")
    if os.path.exists(single):
        with open(single, "r", encoding="utf-8") as f:
            for k, v in json.load(f).items():
                axes[k.upper()] = list(v)
    return axes


def read_dimensions(data_dir: str) -> list:
    dims = []
    files: list[str] = []
    ddir = os.path.join(data_dir, "dimensions")
    if os.path.isdir(ddir):
        files += sorted(glob.glob(os.path.join(ddir, "*.json")))
    single = os.path.join(data_dir, "dimensions.json")
    if os.path.exists(single):
        files.append(single)
    for fp in files:
        with open(fp, "r", encoding="utf-8") as f:
            data = json.load(f)
        items = data["dimensions"] if isinstance(data, dict) else data
        group = os.path.splitext(os.path.basename(fp))[0]
        for it in items:
            it.setdefault("group", group)
            dims.append(dimension_from_dict(it))
    return dims


def load_grammar(*data_dirs: str) -> Grammar:
    """Build a Grammar from one or more data dirs (later dirs overlay earlier)."""
    g = Grammar([], {})
    for d in data_dirs:
        if not d or not os.path.isdir(d):
            continue
        g.axes.update(read_axes(d))         # axis replace-by-name
        g.merge(read_dimensions(d))          # dimension replace-by-key
    return g


def write_grammar(grammar: Grammar, data_dir: str, *,
                  group_field: str = "group") -> dict:
    """Write a grammar back out to a data dir (axes/*.txt + dimensions/*.json).

    Dimensions are bucketed into one JSON file per ``group`` (default 'misc').
    Returns a small manifest of what was written.
    """
    from .grammar import dimension_to_dict
    adir = os.path.join(data_dir, "axes")
    ddir = os.path.join(data_dir, "dimensions")
    os.makedirs(adir, exist_ok=True)
    os.makedirs(ddir, exist_ok=True)
    for name, vals in grammar.axes.items():
        with open(os.path.join(adir, f"{name.lower()}.txt"), "w",
                  encoding="utf-8") as f:
            f.write("\n".join(vals) + "\n")
    buckets: dict[str, list] = {}
    for d in grammar.dimensions:
        buckets.setdefault(getattr(d, group_field, "") or "misc", []).append(d)
    for group, dims in buckets.items():
        payload = {"dimensions": [dimension_to_dict(d) for d in dims]}
        with open(os.path.join(ddir, f"{group}.json"), "w",
                  encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
            f.write("\n")
    return {"axes": len(grammar.axes), "dimension_files": len(buckets),
            "dimensions": len(grammar.dimensions)}
