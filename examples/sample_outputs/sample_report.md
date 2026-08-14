# Interrogation — examples/sample_target/shop.py (Kimi)

- interrogations: **6**  ·  with findings: **6**
- severity: low: 3  ·  info: 1  ·  none: 2

## Top findings

### [low] Cart.add — correctness
`shop.py:23`  ·  _Does this method handle overflow cases correctly?_

**No overflow risk for Python ints; no validation either** (confidence 0.9)

Python integers are arbitrary-precision, so price_cents and qty cannot cause numeric overflow. However, the method appends unchecked input directly to self.items, so extreme values could exhaust memory or produce invalid carts.

→ **Suggestion:** Add input validation for qty > 0 and price_cents >= 0, and consider a maximum cart size.

### [low] Cart.add — quality
`shop.py:23`  ·  _Does this method follow the best practices of its language and ecosystem?_

**No, it is too minimal.** (confidence 0.85)

The method lacks type hints, a docstring, and input validation, which are common Python best practices. It also silently appends raw dictionaries rather than using a dedicated item class or dataclass for structure.

→ **Suggestion:** Add type hints, docstring, and validate that price_cents and qty are non-negative integers.

### [low] Cart.subtotal_cents — performance
`shop.py:26`  ·  _Can this method be made lazy?_

**Yes, but with trade-offs** (confidence 0.85)

The current `sum()` eagerly consumes the generator and returns a scalar. You could return a generator expression `(i["price_cents"] * i["qty"] for i in self.items)` to defer iteration, but callers must then consume it. Alternatively, cache the result with `functools.cached_property`, but `self.items` is mutable so the cache would stale without invalidation.

→ **Suggestion:** If repeated access is the concern, add invalidation-aware caching; if streaming is the goal, return a generator and rename to `line_totals()`.

### [info] Cart.__init__ — quality
`shop.py:20`  ·  _Is this method maintainable to someone seeing it for the first time?_

**Yes, it is maintainable** (confidence 0.95)

The method is a single, idiomatic line that initializes `self.items` to an empty list, which is immediately clear to a new reader. It has no side effects, dependencies, or complex logic, so the cognitive load is minimal. A type hint or brief docstring could help, but it is already easy to understand.

→ **Suggestion:** Add a type hint such as `self.items: list[CartItem] = []` if the item type is known

### [none] Cart.__init__ — correctness
`shop.py:20`  ·  _What input makes this method produce a wrong result?_

**No input can cause a wrong result here.** (confidence 1.0)

The method signature is `def __init__(self):` and accepts no arguments besides `self`. It unconditionally assigns `self.items = []`, which correctly initializes a new cart's item list. With no external input, there is no value that could make this produce an incorrect result.

### [none] Cart.subtotal_cents — quality
`shop.py:26`  ·  _Is this method over-engineered for what it does?_

**No, it is concise and idiomatic.** (confidence 0.95)

The method uses a single generator expression with sum(), which is the standard Pythonic idiom for computing an aggregate from a list. It contains no unnecessary abstraction, caching, or defensive checks, so it is not over-engineered.
