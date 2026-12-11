
# apivalidator

An API request validation service based on a domain-specific language (DSL).

The service allows independent peers to define rules for HTTP requests and validate requests against rules owned by other peers. Each peer operates under its own API key and manages its own set of validation rules.

A validation check consists of submitting a raw HTTP request and specifying the peer whose rules should be applied. The service evaluates the request, returns the result, and stores a record of the check.

## Features

- **API key authentication.** Each peer has its own API key. Secrets are stored as hashes and are not retained in plain text.
- **Peer isolation.** Peers can manage their own rules and access their own check history.
- **Rule definition through DSL.** Validation logic is expressed as named predicates rather than hardcoded application logic.
- **Raw HTTP request parsing.** The service accepts HTTP/1.1 requests as input and extracts their method, path, headers, query parameters, and body.
- **JSON body support.** Rules can inspect individual fields in JSON request bodies, including nested objects.
- **Validation history.** Each submitted check is stored along with its result and a snapshot of the rules used during evaluation.
- **Resource limits.** Limits are applied to request size, rule size, recursion depth, and evaluation time.

## Requirements

- Python 3.12+
- Django 5.2+
- Django REST Framework

The complete dependency lists are available in `requirements.txt` and `requirements-dev.txt`.

## Installation

Clone the repository and install the dependencies:

    git clone https://github.com/DanilaEfimov/apivalidator.git
    cd apivalidator

    python -m venv .venv
    source .venv/bin/activate

    pip install -r requirements-dev.txt

Apply database migrations:

    python manage.py migrate

Start the development server:

    python manage.py runserver

By default, the API will be available at `http://127.0.0.1:8000`.

Configure the environment variables required by the application before starting the server.

## Peers

A peer represents an API client that can define validation rules and submit checks. Each peer has an independent identity and authentication credentials.

Create a peer using the management command:

    python manage.py create_peer <peer_name>

The command generates an API key in the following format:

    <prefix>:<secret>

The secret is displayed only once. The application stores its hash, so the original secret cannot be retrieved later.

Include the API key in requests using the `AV-API-Key` header:

    AV-API-Key: <prefix>:<secret>

Peers are isolated from one another: a peer can manage its own rules and inspect its own submitted checks. It can also submit a check against another peer's rules, but cannot validate a request against its own rules.

## API

The API is organized around two main resources: rules and checks.

Rules describe the conditions that incoming requests must satisfy. Checks represent individual validation attempts made against another peer's rules.

### Rules

Rules belong to the authenticated peer. The rules endpoint provides operations for creating, retrieving, updating, and deleting them.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/rules` | List the authenticated peer's rules |
| POST | `/rules` | Create a rule |
| GET | `/rules/{id}` | Retrieve a rule |
| PUT | `/rules/{id}` | Replace a rule |
| PATCH | `/rules/{id}` | Partially update a rule |
| DELETE | `/rules/{id}` | Delete a rule |

A rule contains a name and a DSL expression. Rules can be activated or deactivated without deleting them. Only active rules participate in validation.

### Checks

The checks endpoint is used to submit HTTP requests for validation and retrieve the history of previous checks.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/checks` | List checks submitted by the authenticated peer |
| POST | `/checks` | Validate a request against another peer's rules |

A check request specifies the target peer and contains the raw HTTP request as a string.

Example:

    curl -X POST http://127.0.0.1:8000/checks \
      -H "AV-API-Key: <your-api-key>" \
      -H "Content-Type: application/json" \
      -d '{
        "target": "peer_name",
        "request": "GET /api/items HTTP/1.1\r\nHost: example.com\r\n\r\n"
      }'

The `request` field contains the HTTP message to be parsed and evaluated. It is not a separate API request to the service: it is the input that the service validates.

The response contains:

- `target` — the peer whose rules were evaluated.
- `verdict` — the validation result.
- `reason` — additional information about the result.
- `snapshot` — the rules used during validation.
- `request` — the submitted HTTP request.

Check history is append-only. Each check stores a snapshot of the rules used during its evaluation. This makes it possible to inspect the conditions that produced a particular result even if the original rules are modified or deleted later.

## DSL

The validation logic is defined using a small domain-specific language. A rule consists of named predicates, each describing one condition that the request must satisfy.

General syntax:

    rule_name := predicate_name: expression, predicate_name: expression

A rule starts with an identifier followed by `:=`. It contains one or more predicates separated by commas. Each predicate has its own identifier and an expression.

All predicates in a rule must evaluate successfully for the rule to pass. Named predicates make rules easier to read and help identify which condition is responsible for a failed validation.

### Request fields

The DSL provides access to the main components of an HTTP request:

| Field | Description |
|---|---|
| `method` | HTTP method, such as `GET`, `POST`, or `DELETE` |
| `path` | Request path |
| `query` | Query parameters |
| `body` | Request body |
| `body.field` | A field in a JSON request body |
| `body.user.id` | A nested field in a JSON request body |

Nested access is supported for body fields. The `method`, `path`, and `query` fields are accessed directly.

HTTP headers are retrieved using the `header()` function:

    header("Content-Type")
    header("Authorization")

### Operators

The language supports comparison, membership, string, regular expression, and logical operators.

| Category | Operators | Purpose |
|---|---|---|
| Equality | `==`, `!=` | Compare values |
| Numeric comparison | `>`, `<`, `>=`, `<=` | Compare numeric values |
| Membership | `in` | Check whether a value belongs to a list |
| String | `starts_with` | Check whether a string starts with a given prefix |
| Regular expressions | `matches` | Match a string against a regular expression |
| Logical | `and`, `or`, `not` | Combine or negate conditions |

The `in` operator accepts a list of literals:

    body.role in ["reader", "editor", "admin"]

The `starts_with` operator compares string prefixes:

    path starts_with "/v1/"

The `matches` operator accepts a regular expression as a string:

    body.email matches "^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}$"

Use `^` and `$` when the expression should match the entire string rather than only its beginning.

### Logical expressions

Predicates can contain logical expressions. The language supports `and`, `or`, and `not`, as well as parentheses for grouping.

For example:

    method == "POST" and (path == "/v1/users" or path == "/v1/accounts")

Operator precedence follows the order `not`, `and`, `or`. Parentheses can be used to make the intended grouping explicit.

Logical expressions evaluate all their operands. They do not use short-circuit evaluation, so an expression should not rely on one condition to prevent an error in another.

### Functions

The DSL provides functions for accessing and processing request data.

| Function | Description |
|---|---|
| `header(name)` | Retrieve an HTTP header by name |
| `exists(value)` | Check whether a value is present |
| `lower(value)` | Convert a string to lowercase |
| `len(value)` | Return the length of a string, list, or dictionary |
| `int(value)` | Convert a string containing an integer to an integer |

Examples:

    exists(header("Authorization"))

    lower(body.role) == "admin"

    len(body.username) >= 3

    int(body.page) > 0

Function arguments are evaluated before the function is called. Functions also enforce their expected argument types, so values should be checked and used according to their intended types.

### Example

The following rule describes validation conditions for a user creation request:

    create_user :=
        method: method == "POST",
        endpoint: path == "/v1/users",
        content_type: lower(header("Content-Type")) == "application/json",
        authorization: exists(header("Authorization")),
        username_length: len(body.username) >= 3 and len(body.username) <= 32,
        email: body.email matches "^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}$",
        role: body.role in ["reader", "editor", "admin"],
        active: body.active == True

This rule combines several language features:

- HTTP method and path comparisons.
- Header retrieval and string normalization.
- Presence checks for request headers.
- Length constraints for string fields.
- Regular expression matching.
- Membership checks against a list of allowed values.
- Boolean comparisons.

The example assumes that the required headers and body fields are present and have the expected types.

Missing request values do not satisfy ordinary comparisons. Use `exists()` when the presence of a value must be checked explicitly. Note that logical operators do not short-circuit: a presence check does not prevent another operand in the same expression from being evaluated.

## Resource limits

The service applies resource limits to prevent excessively large inputs and expensive evaluations.

| Resource | Limit |
|---|---:|
| Request length | 1024 characters |
| Rule length | 512 characters |
| Maximum recursion depth | 8 |
| Regex timeout | 1000 ms |
| Evaluation timeout | 3000 ms |

These limits constrain the amount of work performed while parsing and evaluating user-provided input.

## Tests

Run the test suite using pytest:

    pytest

The project uses pytest, pytest-django, and Hypothesis.

The tests cover the main application components, including request parsing, rule evaluation, serialization, models, and API views.

## License

This project is licensed under the GNU General Public License v3.0. See [LICENSE](LICENSE) for details.
