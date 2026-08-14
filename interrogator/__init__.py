"""interrogator — a universal interrogation compiler for codebases.

Treat every artifact (file, class, function, method, string, dependency, config
key, DB field, route…) as an *object*, then compile a controlled stream of
interrogation questions against each one — optionally executed by an LLM engine
(Kimi / GLM via Ollama Cloud).

    from interrogator import default_grammar, extract, compile

    grammar = default_grammar()
    objs = extract("path/to/code")
    for itr in compile(objs, grammar, sample_per_object=8, seed=0):
        print(itr.question)
"""

from .grammar import Grammar, Dimension, Template
from .taxonomy import default_grammar, DIMENSIONS, AXES, GROUPS
from .loader import load_grammar, write_grammar
from .objects import Object, extract, walk, kind_histogram, KINDS
from .compiler import compile, compile_object, estimate_space, Interrogation
from . import spintax, corpus

__all__ = [
    "Grammar", "Dimension", "Template", "default_grammar", "load_grammar",
    "write_grammar", "DIMENSIONS", "AXES", "GROUPS",
    "Object", "extract", "walk", "kind_histogram", "KINDS",
    "compile", "compile_object", "estimate_space", "Interrogation",
    "spintax", "corpus",
]

__version__ = "0.1.0"
