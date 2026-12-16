# DSL

The `dsl` package implements the domain-specific language used to define HTTP request validation rules. It provides the grammar, parser, abstract syntax tree (AST), expression evaluator, and resource limits.

A DSL rule consists of named predicates. Each predicate describes a condition that must be satisfied by an HTTP request. The evaluator resolves request fields, executes supported functions, applies operators, and produces a validation verdict.

The language is intentionally limited to request inspection and condition evaluation. It does not execute arbitrary Python code or provide general-purpose programming constructs.

## Language structure

A rule consists of an identifier followed by one or more named predicates.

General syntax:

```text
rule_name :=
    predicate_name: expression,
    predicate_name: expression,
    ...
```

For example:

```text
create_user :=
    method: method == "POST",
    endpoint: path == "/v1/users",
    content_type: lower(header("Content-Type")) == "application/json",
    authorization: exists(header("Authorization")),
    username_length: len(body.username) >= 3 and len(body.username) <= 32,
    role: body.role in ["reader", "editor", "admin"]
```

Identifiers follow the pattern `[A-Za-z_][A-Za-z0-9_]*`. They are used for rule names, predicate names, and body field paths.

A rule may contain multiple predicates separated by commas. All predicates must evaluate successfully for the rule to pass.

Predicates are named independently of their expressions. This allows validation conditions to be organized into identifiable parts rather than expressed as one large logical expression.

## Request fields

The language provides access to the following request fields:

| Field | Description |
|---|---|
| `method` | HTTP request method |
| `path` | Request path |
| `query` | Query parameters |
| `body` | Request body |

The request method is normalized to uppercase. HTTP header names are normalized to lowercase and are accessed through the `header()` function.

### Request body

JSON body fields can be accessed using dot notation:

```text
body.username
body.user.id
body.address.city
```

Nested access follows dictionary keys. If a key is absent or an intermediate value is not a dictionary, the result is treated as a missing value.

Arrays can be accessed as values, but indexed access is not supported. For example, `len(body.items)` can inspect an array's length, but `body.items.0` is not a valid array access expression.

The entire body can also be inspected using `body`, for example with `len(body)` when it is a dictionary or list.

### Query parameters

The `query` field represents the request's query parameters as a mapping.

The language supports checking whether query parameters are present and retrieving their count:

```text
exists(query)
len(query) > 0
```

Individual query parameter values do not have a dedicated dotted access syntax.

### HTTP headers

Headers are accessed through:

```text
header("Content-Type")
header("Authorization")
```

Header lookup is case-insensitive.

If a requested header does not exist, `header()` returns a missing-value marker rather than an empty string or `None`.

## Literals and values

The language supports three literal types:

| Type | Examples |
|---|---|
| String | `"GET"`, `"application/json"` |
| Number | `10`, `-5`, `3.14` |
| Boolean | `True`, `False` |

Strings use double quotes. Numbers support integer and decimal notation, including negative values. Boolean literals are case-sensitive.

List literals contain zero or more literal values:

```text
["GET", "POST", "PUT"]
[200, 201, 204]
[True, False]
```

Lists cannot contain expressions, function calls, or nested lists.

The DSL does not define a `null` or `None` literal.

## Operators

The language supports comparison, membership, string, regular expression, and logical operators.

### Comparison operators

| Operator | Description |
|---|---|
| `==` | Equality |
| `!=` | Inequality |
| `>` | Greater than |
| `<` | Less than |
| `>=` | Greater than or equal to |
| `<=` | Less than or equal to |

Comparison operands must resolve to values of the same DSL literal type.

Strings, numbers, and booleans can be compared for equality or inequality. Ordering comparisons are supported for strings and numbers, but not booleans.

The evaluator does not perform implicit type conversion.

For example:

```text
method == "POST"
body.age >= 18
body.active == True
```

Comparing incompatible types produces a `DslComparisonError`.

### Membership operator

The `in` operator checks whether a literal value is equal to one of the values in a list:

```text
method in ["GET", "POST"]
body.role in ["reader", "editor", "admin"]
```

The right operand must be a list literal.

### String operators

The language provides two string-specific operators:

`starts_with` checks whether a string begins with another string.

```text
path starts_with "/api/v1/"
```

`matches` checks a string against a regular expression.

```text
body.email matches "^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}$"
```

The implementation uses `regex.match()`, so matching starts at the beginning of the input string. It does not implicitly require the entire string to match. Use appropriate start and end anchors when full-string matching is required.

Invalid regular expressions and regex execution timeouts result in evaluation errors.

### Logical operators

The language supports:

| Operator | Description |
|---|---|
| `and` | All operands must be satisfied |
| `or` | At least one operand must be satisfied |
| `not` | Negates an expression |

Operator precedence, from highest to lowest:

1. `not`
2. `and`
3. `or`

Parentheses can be used to make grouping explicit:

```text
method == "POST" and (path == "/users" or path == "/accounts")
```

Logical expressions are evaluated eagerly. Both `and` and `or` evaluate all their operands, regardless of whether the result could already be determined.

This is not short-circuit evaluation. An error in any operand can therefore cause the entire expression to fail, even if another operand would otherwise determine its boolean result.

The evaluator also collects failure reasons from unsatisfied operands of logical expressions.

## Functions

The language provides a fixed set of built-in functions.

| Function | Argument | Return value | Description |
|---|---|---|---|
| `header(name)` | String | String or missing | Retrieves an HTTP header |
| `exists(value)` | Any single value | Boolean | Checks whether a value is present |
| `lower(value)` | String | String | Converts a string to lowercase |
| `len(value)` | String, list, dictionary | Number | Returns the length of a value |
| `int(value)` | String | Number | Converts an integer-formatted string to an integer |

Function arguments are evaluated before the function is called. Nested calls are supported:

```text
lower(header("Content-Type")) == "application/json"
int(body.page) > 0
len(body.username) >= 3
```

Function argument counts and types are checked during evaluation rather than by the grammar.

### exists()

`exists()` accepts exactly one argument.

It returns `False` when the argument resolves to a missing value or an empty dictionary. This means that an empty query mapping does not count as present.

A JSON `null` value is different from a missing value and is treated as present by `exists()`.

An empty string or empty list is also treated as present.

Examples:

```text
exists(header("Authorization"))
exists(body.username)
exists(query)
```

### int()

`int()` accepts a string and converts it to an integer.

```text
int(body.page) > 0
```

The function does not accept a numeric value directly. A value that cannot be converted to an integer causes a `DslCallError`.

## Missing values and evaluation errors

The evaluator distinguishes between a missing value and a JSON `null`.

A missing value is represented internally by a dedicated marker. It is returned when a requested header is absent, a body key cannot be found, or the request body itself is unavailable.

`None`, on the other hand, represents an actual JSON `null` value.

Ordinary comparisons involving a missing value produce an unsatisfied verdict rather than an exception:

```text
header("Authorization") == "Bearer token"
```

If the header is absent, the comparison is not satisfied.

The `exists()` function should be used when the presence of a request value must be checked explicitly.

Because logical operators do not short-circuit, a presence check does not prevent another operand from being evaluated. For example, an expression should not rely on `exists(body.age)` to protect an invalid operation involving `body.age`.

### Error categories

The DSL distinguishes between syntax errors and evaluation errors.

`DslSyntaxError` is raised when the source cannot be parsed. It includes a human-readable description and, when available, the line and column of the error.

`DslComparisonError` represents an invalid comparison or an unsupported operand combination.

`DslCallError` represents an invalid function call, including an incorrect argument count, an unexpected argument type, or a failed conversion.

These evaluation errors are different from an ordinary unsatisfied verdict. A syntactically valid rule is not necessarily semantically valid for every possible request.

## Parsing and abstract syntax tree

The public parser entry point is `parse()`:

```python
from apivalidator.dsl.parser import parse

rule = parse(
    'check_method := method: method == "POST"'
)
```

The parser uses Lark with the LALR parsing algorithm.

The grammar is constructed by `get_grammar()` in `grammar.py`. Allowed functions, fields, comparison operators, logical operators, and word operators are defined through enumerations. This keeps the allowed language elements in one place.

`grammar.lark` is a generated representation of the grammar, not an independent source of truth. It can be regenerated using `generate_lark_grammar()`.

The parser transforms the Lark parse tree into an abstract syntax tree.

The AST consists of immutable dataclasses representing:

- Rules and named predicates.
- String, numeric, and boolean literals.
- Request field access.
- Function calls.
- List literals.
- Comparisons.
- Logical expressions.

For example, a logical expression is represented using `AndExpr`, `OrExpr`, and `NotExpr` nodes, while individual conditions are represented by `Comparison`.

The AST separates the syntax of the language from its evaluation. Parsing does not execute expressions or inspect an HTTP request.

## Evaluation

The `Evaluator` class evaluates a parsed rule against a request.

```python
from apivalidator.dsl.parser import parse
from apivalidator.dsl.evaluator import Evaluator, Request

rule = parse(
    'check_method := method: method == "POST"'
)

request = Request(
    method="POST",
    path="/api/users",
)

verdict = Evaluator().evaluate(rule, request)
```

A `Request` object contains the method, path, query parameters, headers, and body. It is immutable, and its method and header names are normalized during initialization.

The evaluator uses a resolver to obtain operand values, dispatch function calls, and apply operators.

Evaluation produces a `Verdict`:

| Field | Description |
|---|---|
| `satisfied` | Whether the evaluated expression or rule is satisfied |
| `what` | Human-readable reasons for failure, when available |

### Expression evaluation

Each expression is evaluated according to its AST node type.

A comparison resolves its operands and applies the corresponding operator. A unary boolean expression evaluates its operand directly and requires a boolean result.

`not` inverts the inner verdict.

`and` is satisfied only when all its operands are satisfied. `or` is satisfied when at least one operand is satisfied. Both operators evaluate all their operands.

### Rule evaluation

A rule is satisfied only when every predicate is satisfied.

Predicates are evaluated in their defined order. Evaluation stops at the first unsatisfied predicate, and its verdict is returned.

This behavior differs from logical expressions inside a predicate: logical `and` and `or` evaluate all their operands, whereas rule evaluation stops at the first failed predicate.

## Resource limits and abuse resistance

The DSL applies resource limits to restrict the cost of parsing and evaluating user-provided rules.

The default values are defined in `limits.py`:

| Resource | Limit |
|---|---:|
| Maximum rule source length | 512 characters |
| Maximum raw request length | 1024 characters |
| Maximum evaluation recursion depth | 8 levels |
| Regular expression timeout | 1000 ms |
| Evaluation timeout | 3000 ms |

The maximum rule length is derived from the maximum request length using `RULE_LEN_FACTOR`, currently set to `0.5`.

The evaluation timeout is configured as 2000 ms plus the regular expression timeout.

### Evaluation budget

The `limit_scope()` context manager creates a resource budget for one evaluation scope.

```python
from apivalidator.dsl.limits import limit_scope
from apivalidator.dsl.evaluator import Evaluator

with limit_scope():
    verdict = Evaluator().evaluate(rule, request)
```

The budget tracks recursive calls and the evaluation deadline. Functions decorated with `with_limits` are charged against the active budget.

The recursion depth is restored when a guarded call completes, including when an exception is raised.

The deadline is based on `time.monotonic()`, so changes to the system clock do not affect it.

The budget is stored in a `ContextVar`, preventing concurrent evaluations in different execution contexts from sharing the same counters.

Resource enforcement through `with_limits` is active only inside a `limit_scope()`. Outside such a scope, guarded functions execute without a budget. The caller is responsible for establishing the scope.

The overall deadline is checked when guarded functions are entered. It does not forcibly interrupt arbitrary Python operations already in progress. Regular expression execution has its own timeout.

### Regular expression limits

Regular expressions are executed using the `regex` package with a timeout of 1000 milliseconds.

This limits the time spent evaluating a potentially expensive pattern. A timeout is reported as a `DslComparisonError`.

These restrictions help prevent excessive computation caused by deeply nested expressions, oversized inputs, and expensive regular expression patterns.

### Request-rate protection

Resource limits and request-rate throttling address different types of abuse.

The DSL package limits the computational cost of individual evaluations. It does not implement HTTP request-rate limiting.

Request throttling belongs to the API layer and is configured independently through the application's DRF throttling classes. Consequently, computational limits do not replace per-peer request-rate limits, and request throttling does not replace evaluation resource limits.