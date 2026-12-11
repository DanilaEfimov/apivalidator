
# apivalidator

An API request validation service based on a domain-specific language (DSL).

Peers authenticate using API keys, manage validation rules, and submit HTTP requests for validation against another peer's active rules.

## Features

- API key authentication
- Hashed storage of API key secrets
- Separate rules for each peer
- DSL for defining validation rules
- Validation of raw HTTP/1.1 requests
- Support for headers, paths, query parameters, and JSON bodies
- Persistent check history and rule snapshots
- Configurable resource limits

## Requirements

- Python 3.12+
- Django 5.2+
- Django REST Framework

See `requirements.txt` and `requirements-dev.txt` for the complete dependency lists.

## Installation

Clone the repository and install the dependencies:

    git clone <repository-url>
    cd apivalidator

    python -m venv .venv
    source .venv/bin/activate

    pip install -r requirements-dev.txt

Apply database migrations:

    python manage.py migrate

Start the development server:

    python manage.py runserver

The API will be available at `http://127.0.0.1:8000`.

Configure the environment variables required by the application before starting the server.

## Peers

Create a peer using the management command:

    python manage.py create_peer <peer_name>

The command generates an API key in the following format:

    <prefix>:<secret>

The secret is displayed only once. Only its hash is stored by the application.

Include the API key in requests using the `AV-API-Key` header:

    AV-API-Key: <prefix>:<secret>

Peers can manage their own rules and submit checks against other peers. A peer cannot submit a check against its own rules.

## API

### Rules

| Method | Endpoint | Description |
|---|---|---|
| GET | `/rules` | List the authenticated peer's rules |
| POST | `/rules` | Create a rule |
| GET | `/rules/{id}` | Retrieve a rule |
| PUT | `/rules/{id}` | Replace a rule |
| PATCH | `/rules/{id}` | Partially update a rule |
| DELETE | `/rules/{id}` | Delete a rule |

### Checks

| Method | Endpoint | Description |
|---|---|---|
| GET | `/checks` | List checks submitted by the authenticated peer |
| POST | `/checks` | Validate a request against another peer's rules |

A check request contains the target peer and the raw HTTP request to validate.

Example:

    curl -X POST http://127.0.0.1:8000/checks \
      -H "AV-API-Key: <your-api-key>" \
      -H "Content-Type: application/json" \
      -d '{
        "target": "peer_name",
        "request": "GET /api/items HTTP/1.1\r\nHost: example.com\r\n\r\n"
      }'

The response contains:

- `target` — the peer whose rules were evaluated
- `verdict` — the validation result
- `reason` — additional information about the result
- `snapshot` — the rules used during validation
- `request` — the submitted request

Check history is append-only. Each check stores a snapshot of the rules used for its evaluation.

## DSL

Rules are defined as a set of named predicates:

    rule_name := predicate_name: expression, predicate_name: expression

All predicates in a rule must evaluate successfully for the rule to pass.

### Available request fields

- `method` — HTTP method
- `path` — request path
- `query` — query parameters
- `body` — request body
- `body.field` — a field in a JSON request body
- `header("Name")` — an HTTP header value

### Operators

- `==`, `!=`
- `>`, `<`, `>=`, `<=`
- `in`
- `starts_with`
- `matches`
- `and`, `or`, `not`

### Functions

- `header(name)`
- `exists(value)`
- `lower(value)`
- `len(value)`
- `int(value)`

### Example

    transfer :=
        method_check: method == "POST",
        path_check: path == "/v1/transfers",
        amount_exists: exists(body.amount),
        amount_min: body.amount > 0,
        amount_max: body.amount <= 1000000,
        currency: body.currency in ["RSD", "EUR", "USD"],
        account: body.account matches "^[0-9]{16}$",
        idempotency: exists(header("Idempotency-Key"))

Missing request values do not satisfy ordinary comparisons. Use `exists()` when checking whether a value is present.

## Resource limits

| Resource | Limit |
|---|---:|
| Request length | 1024 characters |
| Rule length | 512 characters |
| Maximum recursion depth | 8 |
| Regex timeout | 1000 ms |
| Evaluation timeout | 3000 ms |

## Tests

Run the test suite using pytest:

    pytest

The project uses pytest, pytest-django, and Hypothesis.

## License

This project is licensed under the GNU General Public License v3.0. See [LICENSE](LICENSE) for details.
