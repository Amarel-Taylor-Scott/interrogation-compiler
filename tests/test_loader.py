"""Tests for the data-file taxonomy loader and the --data-dir overlay."""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from interrogator import loader  # noqa: E402
from interrogator.taxonomy import default_grammar, BUILTIN_DATA_DIR  # noqa: E402


def test_builtin_data_present_and_loads():
    assert os.path.isdir(os.path.join(BUILTIN_DATA_DIR, "axes"))
    assert os.path.isdir(os.path.join(BUILTIN_DATA_DIR, "dimensions"))
    g = default_grammar()
    assert len(g.dimensions) == 46
    assert g.template_count() == 175
    assert len(g.axes) == 16


def test_every_dimension_has_a_group():
    g = default_grammar()
    assert all(d.group for d in g.dimensions)
    # groups match the dimension filenames
    files = {os.path.splitext(f)[0] for f in
             os.listdir(os.path.join(BUILTIN_DATA_DIR, "dimensions"))}
    assert {d.group for d in g.dimensions} <= files


def test_axis_slots_resolve():
    # every ALL-CAPS slot used in a template should have a matching axis
    g = default_grammar()
    used = set()
    for d in g.dimensions:
        for t in d.templates:
            used |= {s for s in t.slots() if s != "THING"}
    assert used <= set(g.axes), f"unbacked slots: {used - set(g.axes)}"


def test_roundtrip_write_then_load(tmp=None):
    g = default_grammar()
    d = tempfile.mkdtemp()
    loader.write_grammar(g, d)
    g2 = loader.load_grammar(d)
    assert len(g2.dimensions) == len(g.dimensions)
    assert g2.template_count() == g.template_count()
    assert set(g2.axes) == set(g.axes)


def test_overlay_adds_and_overrides():
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, "dimensions"))
    os.makedirs(os.path.join(d, "axes"))
    # a brand-new dimension + an override of the built-in 'security' weight
    with open(os.path.join(d, "dimensions", "custom.json"), "w") as f:
        json.dump({"dimensions": [
            {"key": "vibes", "title": "Vibe check", "applies_to": ["*"],
             "weight": 2.0, "tags": ["fun"],
             "templates": [{"text": "Does this {THING} spark joy?"}]},
            {"key": "security", "title": "Security (overridden)",
             "applies_to": ["*"], "weight": 9.9,
             "templates": [{"text": "Is this {THING} safe?"}]},
        ]}, f)
    with open(os.path.join(d, "axes", "vibe.txt"), "w") as f:
        f.write("good\nbad\n")

    base = default_grammar()
    over = default_grammar(d)
    assert over.by_key("vibes") is not None              # new dimension added
    assert "VIBE" in over.axes                             # new axis added
    assert over.by_key("security").weight == 9.9           # override won
    assert base.by_key("security").weight != 9.9           # base untouched
    # adding one new dimension key => exactly one more than the built-ins
    assert len(over.dimensions) == len(base.dimensions) + 1


def test_axis_file_comments_ignored():
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, "axes"))
    with open(os.path.join(d, "axes", "lang.txt"), "w") as f:
        f.write("# a comment\nRust\n\nGo\n")
    g = loader.load_grammar(d)
    assert g.axes["LANG"] == ["Rust", "Go"]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print("ok", fn.__name__)
    print(f"\n{len(fns)} passed")
