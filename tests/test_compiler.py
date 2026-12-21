"""Tests for object extraction + the compiler/planner."""

import os
import sys
import textwrap

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from interrogator import (objects, compiler, spintax,  # noqa: E402
                          default_grammar)


SAMPLE = textwrap.dedent('''
    """A demo module."""
    import os
    import json

    API_KEY = "secret-value-here"

    class Widget:
        def render(self, x):
            return str(x)

    def helper(a, b):
        return a + b
''')


def _write(tmp, name, text):
    p = os.path.join(tmp, name)
    with open(p, "w") as f:
        f.write(text)
    return p


def test_extract_python_kinds(tmp_path=None):
    import tempfile
    tmp = tempfile.mkdtemp()
    p = _write(tmp, "demo.py", SAMPLE)
    objs = objects.extract_python(p, "demo.py")
    kinds = {o.kind for o in objs}
    assert "module" in kinds
    assert "class" in kinds
    assert "function" in kinds
    assert "method" in kinds
    assert "dependency" in kinds
    assert "constant" in kinds          # API_KEY
    names = {o.name for o in objs}
    assert "Widget" in names
    assert "Widget.render" in names
    assert "helper" in names


def test_module_outline_has_substance():
    import tempfile
    tmp = tempfile.mkdtemp()
    p = _write(tmp, "demo.py", SAMPLE)
    objs = objects.extract_python(p, "demo.py")
    module = next(o for o in objs if o.kind == "module")
    assert "Widget" in module.snippet
    assert "helper" in module.snippet
    assert module.meta["loc"] > 0


def test_object_ids_stable_and_unique():
    import tempfile
    tmp = tempfile.mkdtemp()
    p = _write(tmp, "demo.py", SAMPLE)
    a = objects.extract_python(p, "demo.py")
    b = objects.extract_python(p, "demo.py")
    assert [o.id for o in a] == [o.id for o in b]      # deterministic
    ids = [o.id for o in a]
    assert len(ids) == len(set(ids))                    # unique


def test_applicability_filters_dimensions():
    g = default_grammar()
    # data dimension applies to db_field, not to a plain function
    data_dim = g.by_key("data")
    assert data_dim.applies("db_field")
    assert not data_dim.applies("function")
    # quality applies to everything
    assert g.by_key("quality").applies("function")


def test_compile_is_deterministic_and_deduped():
    import tempfile
    tmp = tempfile.mkdtemp()
    p = _write(tmp, "demo.py", SAMPLE)
    objs = objects.extract_python(p, "demo.py")
    one = [i.question for i in compiler.compile(objs, default_grammar(),
                                                sample_per_object=5, seed=7)]
    two = [i.question for i in compiler.compile(objs, default_grammar(),
                                                sample_per_object=5, seed=7)]
    assert one == two                                   # seed reproducible
    # within a single object, questions are unique
    per_obj = {}
    for itr in compiler.compile(objs, default_grammar(), sample_per_object=5,
                                seed=7):
        per_obj.setdefault(itr.object_id, []).append(spintax.normalize(itr.question))
    for qs in per_obj.values():
        assert len(qs) == len(set(qs))


def test_budget_caps_total():
    import tempfile
    tmp = tempfile.mkdtemp()
    p = _write(tmp, "demo.py", SAMPLE)
    objs = objects.extract_python(p, "demo.py")
    got = list(compiler.compile(objs, default_grammar(), sample_per_object=10,
                                total_budget=12, seed=1))
    assert len(got) == 12


def test_articles_fixed():
    assert compiler._fix_articles("a older one") == "an older one"
    assert compiler._fix_articles("an disclosure") == "a disclosure"
    assert compiler._fix_articles("a function") == "a function"


def test_estimate_space_grows_with_axes():
    import tempfile
    tmp = tempfile.mkdtemp()
    p = _write(tmp, "demo.py", SAMPLE)
    objs = objects.extract_python(p, "demo.py")
    est = compiler.estimate_space(objs, default_grammar())
    assert est["interrogations_with_axes"] > est["interrogations_spintax_only"]
    assert est["objects"] == len(objs)


def test_docs_and_analog_hygiene():
    from pathlib import Path
    import re

    root = Path(__file__).resolve().parents[1]
    docs = {
        name: (root / name).read_text(encoding="utf-8")
        for name in ("README.md", "SKILL.md", "llms.txt", "ATTRIBUTION_AND_PRIOR_ART.md")
    }
    for url in (
        "https://github.com/Amarel-Taylor-Scott/org-brain-generator",
        "https://amarel-taylor-scott.github.io/playgrounds/",
        "https://teleionlabs.com/grader",
        "https://teleionlabs.com/pricing",
    ):
        assert url in docs["README.md"]

    assert docs["SKILL.md"].startswith("---\nname: interrogation-compiler\n")
    assert "70%" in docs["SKILL.md"] and "70%" in docs["README.md"]
    assert "[ATTRIBUTION_AND_PRIOR_ART.md](ATTRIBUTION_AND_PRIOR_ART.md)" in docs["llms.txt"]

    banned_re = re.compile(
        bytes.fromhex(
            "5c6272756c65626f6f5b6b745d5b612d7a5f5d2a7c5c6272756c655b2d5f205d7061636b733f5c62"
            "7c5c62283f3a706f6c6963797c636f6e74726164696374696f6e7c68796769656e657c62696e617279295c732b736869656c645c62"
            "7c5c62617070726f7665645c732b283f3a6974656d733f7c72756c65733f7c7265636f7264733f7c"
            "636f6e74726f6c733f7c706f6c6963283f3a797c696573297c736f75726365733f7c616e73776572"
            "733f7c66656564295c627c5c626163746976655c732b76657269666965645c732b72756c65733f5c62"
        ).decode("utf-8"),
        re.IGNORECASE,
    )
    for name, content in docs.items():
        assert "\u2014" not in content, f"em-dash in {name}"
        assert not banned_re.search(content), f"banned phrase in {name}"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print("ok", fn.__name__)
    print(f"\n{len(fns)} passed")
