"""Command-line interface for the interrogation compiler.

    interrogate space   <path>                 # theoretical question space for a codebase
    interrogate extract <path>                  # list objects (the node graph)
    interrogate compile <path> [-n N] [-o f]    # generate interrogations (no engine)
    interrogate run     <path> [-m kimi] ...    # compile + execute via the engine
    interrogate ideate  [-n 5] [--focus ...]    # engine invents new dimensions
    interrogate dims | axes                      # inspect the taxonomy
    interrogate stats <corpus.jsonl>             # summarize a corpus

Run as ``python3 -m interrogator <cmd>`` or via the ``interrogate`` wrapper.
"""

from __future__ import annotations

import argparse
import json
import sys

from . import objects, compiler, corpus
from .taxonomy import default_grammar
from .grammar import dimension_to_dict


def _fmt_int(n: int) -> str:
    return f"{n:,}"


def _grammar(a):
    """Built-in grammar overlaid by any user --data-dir packs."""
    return default_grammar(*(getattr(a, "data_dir", None) or []))


def cmd_space(a) -> int:
    g = _grammar(a)
    objs = objects.extract(a.path, max_files=a.max_files)
    est = compiler.estimate_space(objs, g)
    print(f"# Interrogation space for {a.path}\n")
    print(f"objects extracted     {_fmt_int(est['objects'])}")
    print(f"dimensions            {est['dimensions']}")
    print(f"templates             {est['templates']}")
    print(f"spintax-only space    {_fmt_int(est['base_questions_per_template_space'])}"
          "   (distinct questions from templates alone)")
    print(f"bound to objects      {_fmt_int(est['interrogations_spintax_only'])}"
          "   (objects x applicable templates, spintax only)")
    print(f"+ context axes        {_fmt_int(est['interrogations_with_axes'])}"
          "   (the full theoretical space for THIS codebase)")
    print("\nby object kind (with axes):")
    for k, v in list(est["by_object_kind"].items())[:15]:
        print(f"  {k:14} {_fmt_int(v)}")
    print("\naxis sizes:")
    print("  " + "  ".join(f"{k}={v}" for k, v in est["axis_sizes"].items()))
    return 0


def cmd_extract(a) -> int:
    objs = objects.extract(a.path, max_files=a.max_files)
    if a.json:
        corpus.write_jsonl(a.json, (o.to_dict() for o in objs))
        print(f"wrote {len(objs)} objects -> {a.json}")
    else:
        hist = objects.kind_histogram(objs)
        print(f"# {len(objs)} objects in {a.path}\n")
        for k, v in hist.items():
            print(f"  {k:14} {v}")
    return 0


def cmd_compile(a) -> int:
    g = _grammar(a)
    objs = objects.extract(a.path, max_files=a.max_files)
    itrs = compiler.compile(objs, g, sample_per_object=a.per_object,
                            total_budget=a.budget, seed=a.seed,
                            dims=a.dims, tags=a.tags, kinds=a.kinds)
    if a.out:
        n = corpus.write_jsonl(a.out, (i.to_dict() for i in itrs))
        print(f"wrote {n} interrogations -> {a.out}")
    else:
        n = 0
        for i in itrs:
            n += 1
            if a.json:
                print(json.dumps(i.to_dict(), ensure_ascii=False))
            else:
                print(f"[{i.object_kind}] {i.object_name} "
                      f"({i.path}:{i.line})  ·  {i.dimension}\n    {i.question}")
        print(f"\n# {n} interrogations", file=sys.stderr)
    return 0


def cmd_run(a) -> int:
    from . import engine
    g = _grammar(a)
    objs = objects.extract(a.path, max_files=a.max_files)
    itrs = list(compiler.compile(objs, g, sample_per_object=a.per_object,
                                 total_budget=a.budget, seed=a.seed,
                                 dims=a.dims, tags=a.tags, kinds=a.kinds))
    if not itrs:
        print("no interrogations compiled (check --dims/--tags or the path)")
        return 1
    avail = engine.available()
    if not avail.get(a.model if a.model in ("kimi", "glm", "ollama") else "ollama", False) \
            and a.model in ("kimi", "glm", "ollama"):
        print(f"engine '{a.model}' not reachable: {avail}", file=sys.stderr)
        return 2
    print(f"running {len(itrs)} interrogations on '{a.model}' "
          f"({a.threads} threads)…", file=sys.stderr)

    done = [0]
    def progress(rec):
        done[0] += 1
        f = rec.get("finding", {})
        sev = f.get("severity", "?")
        if sev in ("critical", "high") or a.verbose:
            print(f"  [{done[0]}/{len(itrs)}] [{sev}] {rec['object_name']}: "
                  f"{f.get('verdict','')}", file=sys.stderr)

    records = engine.run_batch([i.to_dict() for i in itrs], objs,
                               provider=a.model, model=a.model_id,
                               threads=a.threads, on_done=progress)
    out = a.out or "interrogation-corpus.jsonl"
    corpus.write_jsonl(out, records)
    report = corpus.report_markdown(records, title=f"Interrogation — {a.path}")
    rpath = a.report or (out.rsplit(".", 1)[0] + ".report.md")
    with open(rpath, "w", encoding="utf-8") as f:
        f.write(report)
    s = corpus.stats(records)
    print(f"\ncorpus -> {out}  ·  report -> {rpath}")
    print("severity:", s["by_severity"] or "(none surfaced)")
    return 0


def cmd_ideate(a) -> int:
    from . import engine
    g = _grammar(a)
    print(f"asking '{a.model}' for {a.n} new dimensions"
          + (f" focused on '{a.focus}'" if a.focus else "") + "…", file=sys.stderr)
    dims = engine.ideate(g, n=a.n, focus=a.focus, provider=a.model,
                         model=a.model_id)
    if not dims:
        print("engine returned no usable dimensions", file=sys.stderr)
        return 1
    payload = {"dimensions": [dimension_to_dict(d) for d in dims]}
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        print(f"wrote {len(dims)} new dimensions -> {a.out}\n"
              f"merge with: load_dimensions('{a.out}') then grammar.merge(...)")
    else:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    for d in dims:
        print(f"  + {d.key}: {d.title} ({len(d.templates)} templates)",
              file=sys.stderr)
    return 0


def cmd_dims(a) -> int:
    from itertools import groupby
    g = _grammar(a)
    groups = {d.group for d in g.dimensions}
    print(f"# {len(g.dimensions)} dimensions · {g.template_count()} templates · "
          f"{len(groups)} groups\n")
    dims = sorted(g.dimensions, key=lambda d: (d.group, d.key))
    for grp, items in groupby(dims, key=lambda d: d.group):
        print(f"[{grp or 'misc'}]")
        for d in items:
            applies = ",".join(d.applies_to)
            print(f"  {d.key:16} {d.title:30} w={d.weight}  "
                  f"{len(d.templates)} tmpl  applies=[{applies}]")
    return 0


def cmd_axes(a) -> int:
    g = _grammar(a)
    for k, v in g.axes.items():
        print(f"{k} ({len(v)}): {', '.join(v[:8])}"
              + (" …" if len(v) > 8 else ""))
    return 0


def cmd_stats(a) -> int:
    s = corpus.stats(corpus.read_jsonl(a.corpus))
    print(json.dumps(s, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="interrogate", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add_common(p):
        p.add_argument("path")
        p.add_argument("--max-files", type=int, default=5000)

    def add_data_opt(p):
        p.add_argument("--data-dir", nargs="*", default=None,
                       help="user data pack(s) to overlay on the built-in "
                            "taxonomy (dimensions/*.json + axes/*.txt)")

    def add_compile_opts(p):
        p.add_argument("-n", "--per-object", type=int, default=8,
                       help="interrogations sampled per object")
        p.add_argument("--budget", type=int, default=None,
                       help="hard cap on total interrogations")
        p.add_argument("--seed", type=int, default=0)
        p.add_argument("--dims", nargs="*", default=None,
                       help="restrict to dimension keys")
        p.add_argument("--tags", nargs="*", default=None,
                       help="restrict to dimension tags")
        p.add_argument("--kinds", nargs="*", default=None,
                       help="restrict to object kinds (e.g. function method class)")

    p = sub.add_parser("space", help="theoretical question space for a codebase")
    add_common(p); add_data_opt(p); p.set_defaults(fn=cmd_space)

    p = sub.add_parser("extract", help="list objects")
    add_common(p); p.add_argument("--json", help="write objects to JSONL")
    p.set_defaults(fn=cmd_extract)

    p = sub.add_parser("compile", help="generate interrogations (no engine)")
    add_common(p); add_compile_opts(p); add_data_opt(p)
    p.add_argument("-o", "--out", help="write JSONL here")
    p.add_argument("--json", action="store_true", help="emit JSONL to stdout")
    p.set_defaults(fn=cmd_compile)

    p = sub.add_parser("run", help="compile + execute via the engine")
    add_common(p); add_compile_opts(p); add_data_opt(p)
    p.add_argument("-m", "--model", default="kimi",
                   help="engine provider: kimi/glm/ollama")
    p.add_argument("--model-id", default=None,
                   help="override the concrete model id")
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("-o", "--out", help="corpus JSONL path")
    p.add_argument("--report", help="markdown report path")
    p.add_argument("-v", "--verbose", action="store_true")
    p.set_defaults(fn=cmd_run)

    p = sub.add_parser("ideate", help="engine invents new dimensions")
    p.add_argument("-n", type=int, default=5)
    p.add_argument("--focus", default="")
    p.add_argument("-m", "--model", default="kimi")
    p.add_argument("--model-id", default=None)
    p.add_argument("-o", "--out", help="write new dimensions JSON here")
    add_data_opt(p); p.set_defaults(fn=cmd_ideate)

    p = sub.add_parser("dims", help="list taxonomy dimensions")
    add_data_opt(p); p.set_defaults(fn=cmd_dims)
    p = sub.add_parser("axes", help="list context axes")
    add_data_opt(p); p.set_defaults(fn=cmd_axes)
    p = sub.add_parser("stats", help="summarize a corpus JSONL")
    p.add_argument("corpus"); p.set_defaults(fn=cmd_stats)
    return ap


def main(argv=None) -> int:
    ap = build_parser()
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
