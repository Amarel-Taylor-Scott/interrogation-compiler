"""Tests for the spintax/slot expansion engine."""

import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from interrogator import spintax  # noqa: E402


def test_count_simple():
    assert spintax.count("{a|b|c}") == 3
    assert spintax.count("x {a|b} y {c|d|e}") == 6
    assert spintax.count("no choices here") == 1


def test_count_nested():
    # {a|{b|c}} -> a, b, c  => 3
    assert spintax.count("{a|{b|c}}") == 3
    # {the {best|top} way|a way} -> 3
    assert spintax.count("{the {best|top} way|a way}") == 3


def test_enumerate_matches_count():
    t = "Is this {best|optimal} for {x|y|z}?"
    everything = list(spintax.enumerate_all(t))
    assert len(everything) == spintax.count(t) == 6
    assert len(set(everything)) == 6


def test_slots_unknown_stay_literal():
    t = "How would {INDUSTRY} do this?"
    assert spintax.sample(t) == "How would {INDUSTRY} do this?"
    assert spintax.count(t) == 1  # unknown slot counts as 1


def test_slots_with_ctx():
    t = "How would {INDUSTRY} do this {THING}?"
    ctx = {"INDUSTRY": ["banking", "defense", "gaming"], "THING": ["function"]}
    assert spintax.count(t, ctx) == 3
    outs = set(spintax.enumerate_all(t, ctx))
    assert outs == {
        "How would banking do this function?",
        "How would defense do this function?",
        "How would gaming do this function?",
    }


def test_sample_is_seeded_reproducible():
    t = "{a|b|c|d|e} {f|g|h|i|j}"
    r1 = random.Random(42)
    r2 = random.Random(42)
    assert spintax.sample(t, rng=r1) == spintax.sample(t, rng=r2)


def test_combined_spintax_and_slots():
    t = "Is this the {best|ideal} {THING} for {SCALE}?"
    ctx = {"THING": ["query"], "SCALE": ["10x load", "1ms latency"]}
    assert spintax.count(t, ctx) == 2 * 2
    assert all("query" in s for s in spintax.enumerate_all(t, ctx))


def test_normalize():
    assert spintax.normalize("  Hello   WORLD ") == "hello world"


def test_unbalanced_braces_are_literal():
    # a stray brace shouldn't crash the parser
    assert "broken" in spintax.sample("a {broken thing")


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print("ok", fn.__name__)
    print(f"\n{len(fns)} passed")
