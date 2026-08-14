"""Object extraction — turn a codebase into a graph of interrogatable nodes.

Everything is an *object*: a file, a class, a function, a method, a constant, a
notable string literal, an import (dependency), a config key, a route. Each gets
a stable id, a ``kind`` (which drives which interrogation dimensions apply), and
a small snippet for the engine to look at.

Extractors are best-effort and dependency-free:

* ``extract_python`` — full ``ast`` walk (classes, funcs, methods, constants,
  string literals, imports).
* ``extract_generic`` — one file-level object + simple config-key objects for
  ``.env``/``.ini``/``.yaml``/``.json``-ish files.
* ``walk`` — recurse a root, skipping the usual noise dirs, dispatch by suffix.

A ``codemap`` bridge (``from_codemap``) is provided but optional — it shells out
to a ``codemap`` CLI if present and ingests its symbols. The point is that the
compiler doesn't care *how* objects were found, only that they are typed nodes.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import subprocess
from dataclasses import dataclass, field, asdict
from typing import Iterable, Iterator

# Object kinds — the vocabulary the taxonomy's ``applies_to`` rules match on.
KINDS = (
    "file", "module", "package", "class", "function", "method", "variable",
    "constant", "string", "import", "dependency", "config", "config_key",
    "env_var", "api_route", "query", "regex", "schema", "db_field", "db_record",
    "table", "service", "component", "prompt", "pipeline", "test", "comment",
    "type", "relationship",
)

_SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist",
              "build", ".mypy_cache", ".pytest_cache", ".tox", "vendor",
              "site-packages", ".idea", ".next", "target"}
_TEXT_SUFFIXES = {".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java",
                  ".rb", ".php", ".c", ".cc", ".cpp", ".h", ".hpp", ".cs",
                  ".sql", ".sh", ".yaml", ".yml", ".toml", ".ini", ".cfg",
                  ".json", ".env", ".md"}


@dataclass
class Object:
    """One interrogatable node in the codebase graph."""
    kind: str
    name: str
    path: str
    line: int = 0
    lang: str = ""
    snippet: str = ""
    meta: dict = field(default_factory=dict)
    id: str = ""

    def __post_init__(self) -> None:
        if not self.id:
            raw = f"{self.kind}:{self.path}:{self.line}:{self.name}"
            self.id = hashlib.sha1(raw.encode()).hexdigest()[:12]

    def to_dict(self) -> dict:
        return asdict(self)


def _lang_for(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    return {".py": "python", ".js": "javascript", ".ts": "typescript",
            ".tsx": "typescript", ".jsx": "javascript", ".go": "go",
            ".rs": "rust", ".java": "java", ".rb": "ruby", ".php": "php",
            ".c": "c", ".cc": "cpp", ".cpp": "cpp", ".cs": "csharp",
            ".sql": "sql", ".sh": "bash"}.get(ext, ext.lstrip(".") or "text")


def _snippet(lines: list[str], start: int, end: int, limit: int = 1400) -> str:
    chunk = "".join(lines[max(0, start - 1): end])
    return chunk[:limit]


# --- Python AST extractor ------------------------------------------------

_ROUTE_DECOS = {"route", "get", "post", "put", "delete", "patch", "app", "router"}
_DEP_STDLIB_HINT = {"os", "sys", "re", "json", "math", "typing", "dataclasses",
                    "collections", "itertools", "functools", "pathlib"}


def extract_python(path: str, rel: str | None = None) -> list[Object]:
    rel = rel or path
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            src = f.read()
        tree = ast.parse(src)
    except (OSError, SyntaxError, ValueError):
        return []
    lines = src.splitlines(keepends=True)
    objs: list[Object] = [Object("module", os.path.basename(rel), rel, 1,
                                 "python", _snippet(lines, 1, 4))]
    seen_deps: set[str] = set()

    def visit(node: ast.AST, cls: str | None = None) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                kind = "method" if cls else "function"
                end = getattr(child, "end_lineno", child.lineno)
                decos = [_deco_name(d) for d in child.decorator_list]
                is_route = any(any(k in (d or "") for k in _ROUTE_DECOS)
                               for d in decos)
                name = f"{cls}.{child.name}" if cls else child.name
                objs.append(Object(
                    "api_route" if is_route else kind, name, rel, child.lineno,
                    "python", _snippet(lines, child.lineno, min(end, child.lineno + 30)),
                    {"decorators": decos, "args": [a.arg for a in child.args.args],
                     "class": cls}))
                if is_route:  # still also interrogate it as a function body
                    objs.append(Object(kind, name, rel, child.lineno, "python",
                                       _snippet(lines, child.lineno, child.lineno + 6),
                                       {"class": cls}))
                visit(child, cls)
            elif isinstance(child, ast.ClassDef):
                end = getattr(child, "end_lineno", child.lineno)
                bases = [_deco_name(b) for b in child.bases]
                objs.append(Object("class", child.name, rel, child.lineno,
                                   "python", _snippet(lines, child.lineno,
                                                      min(end, child.lineno + 20)),
                                   {"bases": bases}))
                visit(child, child.name)
            elif isinstance(child, (ast.Import, ast.ImportFrom)):
                mod = (getattr(child, "module", None) or
                       (child.names[0].name if child.names else "")) or ""
                top = mod.split(".")[0]
                if top and top not in seen_deps:
                    seen_deps.add(top)
                    objs.append(Object(
                        "dependency", top, rel, child.lineno, "python",
                        _snippet(lines, child.lineno, child.lineno),
                        {"stdlib_hint": top in _DEP_STDLIB_HINT}))
            elif isinstance(child, ast.Assign) and cls is None:
                for t in child.targets:
                    if isinstance(t, ast.Name) and t.id.isupper():
                        objs.append(Object("constant", t.id, rel, child.lineno,
                                           "python",
                                           _snippet(lines, child.lineno, child.lineno)))
                visit(child, cls)
            else:
                visit(child, cls)

    visit(tree)
    # Give the module object a real outline so module-level interrogation has
    # substance (not just the docstring preamble).
    classes = [o.name for o in objs if o.kind == "class"]
    funcs = [o.name for o in objs if o.kind == "function"]
    deps = [o.name for o in objs if o.kind == "dependency"]
    doc = (ast.get_docstring(tree) or "").strip().replace("\n", " ")
    objs[0].snippet = (
        f'module {os.path.basename(rel)} — """{doc[:240]}"""\n'
        f"imports: {', '.join(deps[:20])}\n"
        f"classes: {', '.join(classes[:30]) or '(none)'}\n"
        f"functions: {', '.join(funcs[:40]) or '(none)'}")[:1400]
    objs[0].meta = {"classes": classes, "functions": funcs, "deps": deps,
                    "loc": len(lines)}
    # Notable string literals (length-filtered to skip noise).
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            s = node.value.strip()
            if 8 <= len(s) <= 200 and (" " in s or "/" in s or "%" in s):
                objs.append(Object("string", s[:40], rel,
                                   getattr(node, "lineno", 0), "python", s,
                                   {"len": len(s)}))
    return objs


def _deco_name(node: ast.AST) -> str:
    try:
        return ast.unparse(node)  # py3.9+
    except Exception:
        return getattr(node, "id", getattr(node, "attr", ""))


# --- generic extractor ---------------------------------------------------

def extract_generic(path: str, rel: str | None = None) -> list[Object]:
    rel = rel or path
    lang = _lang_for(path)
    objs = [Object("file", os.path.basename(rel), rel, 1, lang)]
    base = os.path.basename(path).lower()
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return objs
    objs[0].snippet = text[:1200]
    # Config-ish files → one object per top-level key=value / "key":.
    if base.endswith((".env",)) or base in ("makefile",) or \
       path.endswith((".ini", ".cfg", ".toml", ".env")):
        for i, ln in enumerate(text.splitlines(), 1):
            s = ln.strip()
            if not s or s.startswith(("#", ";", "[")):
                continue
            if "=" in s:
                key = s.split("=", 1)[0].strip()
                if key and len(key) < 60:
                    kind = "env_var" if base.endswith(".env") else "config_key"
                    objs.append(Object(kind, key, rel, i, lang, s[:120]))
    return objs


# --- codemap bridge (optional) -------------------------------------------

def from_codemap(query: str = "", *, binary: str = "codemap",
                 limit: int = 500) -> list[Object]:
    """Best-effort ingest of symbols from a ``codemap`` index, if installed."""
    exe = binary
    if not _which(exe):
        alt = os.path.expanduser("~/.local/bin/codemap")
        if not os.path.exists(alt):
            return []
        exe = alt
    try:
        out = subprocess.run([exe, "search", query or "", "--json"],
                             capture_output=True, text=True, timeout=30)
        data = json.loads(out.stdout or "[]")
    except Exception:
        return []
    objs = []
    for r in (data if isinstance(data, list) else data.get("results", []))[:limit]:
        objs.append(Object(r.get("kind", "function"), r.get("name", "?"),
                           r.get("path", "?"), int(r.get("line", 0) or 0),
                           r.get("lang", ""), r.get("signature", "")))
    return objs


def _which(name: str) -> bool:
    return subprocess.run(["which", name], capture_output=True).returncode == 0


# --- directory walk ------------------------------------------------------

def walk(root: str, *, max_files: int = 5000,
         suffixes: Iterable[str] | None = None) -> Iterator[Object]:
    suffixes = set(suffixes) if suffixes else _TEXT_SUFFIXES
    count = 0
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in sorted(dirs) if d not in _SKIP_DIRS
                   and not d.startswith(".")]
        for fn in sorted(files):
            ext = os.path.splitext(fn)[1].lower()
            if ext not in suffixes:
                continue
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, root)
            if ext == ".py":
                yield from extract_python(full, rel)
            else:
                yield from extract_generic(full, rel)
            count += 1
            if count >= max_files:
                return


def extract(root: str, **kw) -> list[Object]:
    """Extract all objects under ``root`` (file or directory)."""
    if os.path.isfile(root):
        if root.endswith(".py"):
            return extract_python(root, os.path.basename(root))
        return extract_generic(root, os.path.basename(root))
    return list(walk(root, **kw))


def kind_histogram(objs: list[Object]) -> dict[str, int]:
    h: dict[str, int] = {}
    for o in objs:
        h[o.kind] = h.get(o.kind, 0) + 1
    return dict(sorted(h.items(), key=lambda kv: -kv[1]))
