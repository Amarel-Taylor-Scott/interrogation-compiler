# Authoring questions

The question bank is **data**, separated from the engine. You grow it by editing
data files — never by touching Python. There are three layers:

1. **Built-ins** — `interrogator/data/` (ships with the package).
2. **Your packs** — any directory with the same shape, layered on top via
   `--data-dir`, `INTERROGATOR_DATA_DIR`, or `default_grammar("path")`.
3. **The engine** — `interrogate ideate` writes *new* dimensions in this exact
   schema for you to review and drop into a pack.

## Data layout

```
<pack>/
  axes/
    industry.txt        # one value per line; '#' comments ignored
    moneyrisk.txt       # filename (UPPERCASED, minus .txt) is the {SLOT} name
  dimensions/
    fintech.json        # filename (minus .json) is the default `group`
    security.json
```

A directory may contain only `axes/`, only `dimensions/`, or both. (Single-file
forms `axes.json` and `dimensions.json` also work.)

## A dimension

```json
{
  "dimensions": [
    {
      "key": "money_safety",            // unique id; same key overrides a built-in
      "title": "Money handling safety",
      "group": "fintech",               // bucket; defaults to the filename
      "applies_to": ["function", "method", "db_field", "api_route"],
      "weight": 1.5,                     // sampling preference (higher = more likely)
      "tags": ["fintech", "correctness"],
      "templates": [
        {"text": "Does this {THING} risk {MONEYRISK}, and how is it prevented?", "weight": 1.5},
        {"text": "Are amounts here {integer cents|a decimal type} rather than floats?"}
      ]
    }
  ]
}
```

* **`applies_to`** — object kinds this dimension fires on, or `["*"]` for all.
  Valid kinds: `file module package class function method variable constant
  string import dependency config config_key env_var api_route query regex schema
  db_field db_record table service component prompt pipeline test comment type
  relationship`. (Run `interrogate extract <path>` to see which kinds your code
  actually has.)
* **`weight`** — relative likelihood under sampling, on both the dimension and
  each template. Effective weight = dimension.weight × template.weight.
* **`tags`** — free-form; filter with `--tags`.
* **`group`** — organizational bucket (and the default file name when writing
  back out). Shown by `interrogate dims`.

## Template syntax (spintax + slots)

| Construct | Meaning | Example |
|---|---|---|
| `{a\|b\|c}` | pick one alternative (nestable) | `{best\|optimal\|cleanest}` |
| `{THING}` | the object's kind, filled by the compiler | `this {THING}` → `this function` |
| `{NAME}` | ALL-CAPS slot filled from axis `NAME` | `{INDUSTRY}`, `{SCALE}`, `{MONEYRISK}` |

Rules:

- A brace group is **spintax** if it contains a top-level `|`, otherwise an
  ALL-CAPS body is a **slot**. `{the {best|top} way|a way}` nests fine.
- An unknown slot is left literal (so a template referencing an axis you haven't
  added still works, it just won't vary).
- Write `{a|an}`-sensitive phrasing loosely; the compiler repairs obvious a/an
  agreement after filling slots.

Count a single template's expansions before committing:

```python
from interrogator import spintax, default_grammar
g = default_grammar()
t = "How would {INDUSTRY} build this {THING} for {SCALE}?"
print(spintax.count(t, {**g.axes, "THING": ["x"]}))   # industries × scales
```

## Adding an axis

Create `axes/<name>.txt`, one value per line (blank lines and `#` comments
ignored). The slot is the uppercased filename: `axes/moneyrisk.txt` → `{MONEYRISK}`.
Reference it from any template. Bigger axes multiply the question space linearly.

## Validate your pack

```bash
./interrogate dims  --data-dir <pack>        # is the dimension present & grouped?
./interrogate axes  --data-dir <pack>        # is the axis loaded?
./interrogate compile <target> --data-dir <pack> --dims <your_key>   # eyeball questions
```

The test suite has a check (`test_axis_slots_resolve`) that every slot used by a
template has a backing axis — a good thing to mirror for your own packs.

## Let the engine draft dimensions

```bash
./interrogate ideate -n 6 --focus "real-time streaming" -m kimi -o pack/dimensions/streaming.json
```

Review the JSON, trim, and it's ready to load. This is how to go from dozens to
thousands of well-formed questions quickly without writing each by hand.
