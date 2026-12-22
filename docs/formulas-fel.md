# FEL formulas

Factbase Expression Language (FEL) is the closed, decimal expression language used for calculated fields, Markdown interpolation, `eval`, and derived observations. It is deliberately small: FEL is not Python, JavaScript, SQL, or a general-purpose programming language. It has no assignments, conditionals, loops, strings, booleans, arrays, object construction, comparison operators, or implicit external fetches.

## Where FEL is used

- A Markdown inline code span whose trimmed content starts with `=` is an interpolation, for example `` `= @rain.value * 2` ``.
- A fenced Markdown block with info string `fel` declares named formulas. Each non-empty line is `name = expression`; the name must be a unique identifier.
- A record with an `expression` field exposes the expression as its calculated `value`.
- `eval` evaluates one expression and returns its decimal value plus unit, period, dimensions, trace, and component versions.
- `render` evaluates formulas in a Markdown entity and returns the computed Markdown, named values, and trace. It does not modify the source.
- `derive-observation` writes a `DerivedObservation` whose expression is evaluated through the same engine when read.

The authoritative operation contract is always the installed CLI's `schema --json` and each operation's `--help` output.

## Literals and references

A numeric literal is an unsigned decimal containing digits and, optionally, one decimal point: `15`, `0.25`, and `100.00` are valid. Unary `+` and `-` are supported. Numeric values use decimal arithmetic; they are not binary floating-point values.

A reference has this form:

```text
@OBJECT_ID.FIELD
@OBJECT_ID#REV.FIELD
```

`OBJECT_ID` follows Factbase's ID syntax. The optional `#REV` pins the reference to that revision. Without it, the current resolved object is used. Aliases can resolve to an object when unambiguous. The field must be a scalar numeric field or a calculated field; missing fields and list-valued fields fail. An object may expose a formula field declared in its Markdown `fel` fence, or `value` may be calculated from its `expression` field.

Inside a formula belonging to an object, an identifier without `@` can refer to a field of that same object. This does not introduce variables or assignment. A field name that conflicts with a named formula is rejected as ambiguous.

## Operators and built-ins

The arithmetic operators are:

| Operator | Meaning |
| --- | --- |
| `+` | addition |
| `-` | subtraction; also unary negation |
| `*` | multiplication |
| `/` | division |
| `( ... )` | grouping |

Multiplication and division bind more tightly than addition and subtraction. There are no exponentiation, modulo, comparison, logical, concatenation, or conditional operators.

The built-in functions are:

- `sum(a, b, ...)` combines arguments by addition.
- `min(a, b, ...)` returns the smallest value.
- `max(a, b, ...)` returns the largest value.
- `abs(a)` returns the absolute value.
- `round(a, places)` rounds to the requested decimal places.
- `format(a, places)` keeps the requested display precision for the rendered result. It is represented as a decimal quantity, not a string formatting language.

`places` must be an integer literal from 0 through 18. `sum`, `min`, and `max` require the same compatibility rules as their corresponding arithmetic operations. A trusted local extension may register a FEL function or aggregate; such components are resolved by the application registry, included in `components`, and remain subject to the engine's `Quantity` contract. Unregistered names fail as unknown functions. FEL does not load arbitrary code from an expression.

Examples:

```text
@revenue.value - @cost.value
(@revenue.value / @revenue#2.value) * 100
sum(@q1.value, @q2.value, @q3.value)
round(@revenue.value / @units.value, 2)
abs(change)
```

## Units, dimensions, and periods

Every evaluated value is a `Quantity` containing a decimal value and optional `unit`, `period`, and `dimensions` metadata.

- Addition, subtraction, `min`, and `max` require exactly matching units.
- Multiplication rejects two non-empty units; compound units are unsupported. One unit may pass through a multiplication with a unitless value.
- Division permits a unitless divisor, or division by a quantity with the same unit. Dividing by a matching unit clears the resulting unit. Incompatible units fail.
- Periods and dimensions must match. Multiplication and division can combine a value with a value lacking that metadata; conflicting non-empty metadata fails.
- FEL never performs automatic unit conversion, currency conversion, dimensional algebra, or period aggregation.

A field's unit is read from its metadata, including a scalar object carrying a `value` and qualifiers. Observation metadata can supply `period`, `start`, `end`, `dimensions`, and related qualifiers. `derive-observation` accepts an optional JSON `period`, `unit`, and `currency` and stores those declarations; it does not add automatic conversion.

## Provenance and derived observations

Each resolved field adds a trace entry with object ID, revision, field, type, type revision, origin, evidence, and resolved citations. The origin distinguishes stored values, evidence-disclosed values, and calculated values. Evidence references are resolved at their pinned evidence revision when specified, and evidence bindings are verified. `eval` returns this trace and the versions of any resolved extension components in `components`.

`derive-observation NAME EXPRESSION` is the explicit write path for a derived result. It creates a revisioned `DerivedObservation` containing the expression and optional unit, period, and currency. Its expression is not silently converted into an independent asserted source fact. Reading the derived observation evaluates the expression and exposes the input trace. Use explicit evidence and observation workflows when a result needs source-backed provenance; FEL trace records calculation inputs and their evidence, not a claim that a calculation independently proves its inputs.

## `eval`, `render`, and `read`

### `eval`

```sh
$FB eval '@rain.value * 2' --json
$FB eval '@rain#1.value + 3' --as-of SNAPSHOT --json
```

`eval` evaluates one expression without creating a revision. Its JSON result contains `value`, `unit`, `period`, `dimensions`, `trace`, and `components`. The expression may use explicit object references and cannot rely on a Markdown document's local named formulas unless it is evaluated in that row's context.

### `render`

```sh
$FB render note --json
$FB render note --rev 2
```

`render` evaluates the named FEL blocks and inline `` `= ...` `` spans in the selected Markdown entity and returns the resulting body plus formula values and trace. It computes a presentation result in memory; it does not rewrite the Markdown source or create a revision. `render` is strict by default: an invalid formula fails the operation rather than silently inserting a placeholder.

### `read`

`read` is the normal inspection operation and follows the entity's presentation/read path. A read of a Markdown entity can expose the entity and its rendered context according to the selected output mode; `read --trace` requests provenance details. `read` is not a formula authoring operation. Historical selectors such as `--rev` or `--as-of` pin the read and must not refresh a provider or reinterpret a historical formula. Use `eval` for one expression, `render` for a complete Markdown rendering, and `read` for the entity's ordinary progressive-disclosure view.

## What creates a revision

- `eval` creates no revision.
- `render` creates no revision and never modifies the source body.
- `read` and `check` are audit/read operations and do not author formula results.
- Writing or editing a Markdown body creates a revision through the normal write transaction; a later render computes its formulas from that revision.
- `derive-observation` creates a revisioned derived entity. Updating, deleting, recovering, or reverting that entity follows the ordinary revision rules.
- `observe` writes an observation revision. It does not make FEL evaluation implicit; use `derive-observation` when the value is formula-derived.

## Failures and unsupported expressions

Common stable diagnostics from tolerant rendering include:

| Code | Typical cause |
| --- | --- |
| `division_by_zero` | zero divisor or decimal arithmetic failure |
| `missing_field` | unresolved object, missing field, or missing calculated input |
| `unit_mismatch` | incompatible unit, period, or dimensions |
| `cycle/limit` | formula cycle or recursion/depth limit |
| `invalid_token` | unsupported syntax, token, function, or malformed expression |

Expressions are bounded: an expression is limited to 4096 characters, evaluation has step/depth limits, and numeric magnitudes/digit counts are limited. Formula cycles, duplicate formula names, ambiguous fields or aliases, list-valued fields, non-finite extension results, malformed parentheses, strings, identifiers that are not fields, and all unsupported operators fail. Tolerant document rendering can replace a failed interpolation or named formula with a diagnostic marker, but ordinary `render` is strict.

FEL also does not perform network access, provider refresh, database queries, graph traversal, revision writes, provenance invention, automatic conflict resolution, or automatic conversion. Those actions belong to explicit Factbase operations and adapters.

## Checking results

1. Confirm the operation and parameter shape with `$FB schema --json`, `$FB eval --help`, `$FB render --help`, and `$FB derive-observation --help`.
2. Run a small expression with `--json` and inspect `value`, `unit`, `period`, `dimensions`, and every `trace` entry.
3. Pin references with `#REV` when a reproducible historical calculation is required.
4. Use `render --json` to inspect the computed body, named `values`, and trace before presenting Markdown.
5. Run `$FB check` after changing formula-bearing entities. It validates formulas, references, evidence, and document integrity.
6. Check revision history separately with `$FB history ID`; a successful `eval` or `render` does not appear as a new revision.

A compact end-to-end example:

```sh
$FB put rain observation '{"value":"15","value_type":"decimal"}' --id rain
$FB put factor observation '{"value":"2","value_type":"decimal"}' --id factor
$FB eval '@rain.value * @factor.value' --json
$FB derive-observation 'Double rain' '@rain.value * @factor.value' --unit mm --id double-rain --json
$FB read double-rain --json
$FB history double-rain
```

The final `history` command verifies that the explicit derived-observation write created a revision; the preceding `eval` did not.
