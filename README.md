# apivalidator

An API request validation service built around peer-owned rules and a domain-specific language (DSL).

APIValidator parses raw HTTP/1.1 requests and evaluates them against the active rules of a target peer. A peer can manage its own rules, submit checks against other peers, and inspect the history of checks it has requested. Each check stores the result together with a snapshot of the rules used during evaluation.

<p align="center">
  <img src="screenshots/control_your_api.png" alt="Control your API" width="49%">
  <img src="screenshots/your_devices_your_rules.png" alt="Your devices, your rules" width="49%">
</p>

## Capabilities

- **Peer authentication.** API clients authenticate with individual API keys; only keyed hashes of key secrets are stored.
- **Peer isolation.** Rule ownership and check history are scoped to the requesting peer.
- **DSL-based rules.** Validation conditions are defined as named predicates and evaluated against parsed request data.
- **HTTP request parsing.** The service accepts raw HTTP/1.1 messages and extracts the method, path, headers, query parameters, and JSON body.
- **Check history.** Each validation attempt stores its result and a snapshot of the active rules used.
- **Trusted devices.** Browser access is granted through a device approval and session-redemption flow.
- **Resource controls.** Request size, rule size, evaluator depth, regular-expression time, evaluation time, and scoped request rates are limited.

## Overview

The project separates the identity of an API client from the browser devices used to access its web interface:

- A **peer** is an API client. It owns validation rules and is identified by an API key.
- A **rule** is a named set of predicates expressed in the DSL.
- A **check** is a request from one peer to validate an HTTP message against another peer's active rules.
- A **device** is a trusted browser associated with a peer. It can obtain a session for the web interface after an approval flow.

A peer cannot submit a check against its own rules. Rule ownership and check history are scoped to the requesting peer.

## Interaction model

The service interaction consists of peer registration, rule definition, and cross-peer request validation. The diagram summarizes this flow at a high level; it is not an installation or API reference.

<p align="center">
  <img src="screenshots/usage_steps.png" alt="High-level APIValidator interaction flow" width="88%">
</p>

## Requirements

- Python 3.12+
- Django 5.2+
- Django REST Framework 3.16+

The complete dependency lists are available in `requirements.txt` and `requirements-dev.txt`.

## Installation

Clone the repository and install the dependencies:

```bash
git clone https://github.com/DanilaEfimov/apivalidator.git
cd apivalidator

python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

Create a `.env` file in the project root and set the required values:

```dotenv
SECRET_KEY=replace-with-a-long-random-value
API_KEY_PEPPER=replace-with-a-separate-long-random-value
```

`SECRET_KEY` is used by Django and by the device confirmation-code hashing function. `API_KEY_PEPPER` is used when hashing API key secrets. It must remain stable: changing it invalidates previously issued API keys.

Apply database migrations and start the development server:

```bash
python manage.py migrate
python manage.py runserver
```

The development server is available at `http://127.0.0.1:8000/` by default. The supplied settings are intended for local development; review the Django security settings before deploying the service.

## Peers and authentication

A peer represents an API client, not an individual human user. Create one using the management command:

```bash
python manage.py create_peer <peer_name>
```

The command generates an API key in the form:

```text
<prefix>:<secret>
```

The complete key is displayed once. Only a keyed hash of the secret is stored. The key must be supplied in the `AV-API-Key` header when calling authenticated API endpoints:

```http
AV-API-Key: <prefix>:<secret>
```

Peers are isolated from one another. A peer can create, retrieve, update, and delete its own rules and list the checks it has submitted. It can submit a check against another peer's rules, but cannot use its own rules as the target.

## Devices and browser sessions

A device represents a browser trusted by a peer. Device registration uses an approval flow rather than treating a browser as a separate peer:

1. The browser creates a device registration request and receives a confirmation code.
2. An already authorized peer approves the request through the device approval endpoint.
3. The requesting browser redeems the approved request using its browser secret and receives a session.

Confirmation codes are six digits. Trust requests expire after five minutes, and an approved request can issue a browser session only once. Device and peer revocation prevent the corresponding device session from authenticating.

The browser interface provides the landing page, peer registration form, device registration form, and a session-protected dashboard. The API key remains the credential for peer-to-peer API access; a trusted-device session is used for browser access.

## API

The API endpoints are grouped under `/api`. All API endpoints that require peer authentication accept the `AV-API-Key` header.

### Rules

Rules belong to the authenticated peer. The rules endpoint provides the following operations:

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/rules` | List the authenticated peer's rules |
| `POST` | `/api/rules` | Create a rule |
| `GET` | `/api/rules/{id}` | Retrieve a rule |
| `PUT` | `/api/rules/{id}` | Replace a rule |
| `PATCH` | `/api/rules/{id}` | Partially update a rule |
| `DELETE` | `/api/rules/{id}` | Delete a rule |

A rule contains a name, a DSL source, and an `is_active` flag. Inactive rules are retained but are not used during checks.

### Checks

Checks are append-only records of validation attempts initiated by the authenticated peer.

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/checks` | List checks submitted by the authenticated peer |
| `POST` | `/api/checks` | Validate a raw HTTP request against another peer's rules |

A check request contains the target peer and the raw HTTP message to evaluate:

```bash
curl -X POST http://127.0.0.1:8000/api/checks \
  -H 'AV-API-Key: <your-api-key>' \
  -H 'Content-Type: application/json' \
  -d '{
    "target": "peer_name",
    "request": "GET /v1/items HTTP/1.1\r\nHost: example.test\r\n\r\n"
  }'
```

The `request` field contains the HTTP message being validated. It is not a second request to APIValidator. The `target` must identify a peer other than the authenticated requester.

The response includes the target, verdict, reason, rule snapshot, and submitted request. The snapshot contains the DSL sources of the active rules used for the check. It remains attached to the history record if those rules are later changed or deleted.

### Playground

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/playground` | Evaluate a rule against a raw HTTP request without creating a check-history record |

The playground uses the request parser and DSL evaluator, but does not append a `CheckEvent` to the peer's check history.

### Device endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/devices/approve/` | Approve a device registration request; requires peer authentication |
| `POST` | `/api/devices/redeem/` | Redeem an approved request and issue a browser session |
| `GET`, `POST` | `/api/devices/register/` | Open and submit the browser device registration form |

## Domain-specific language

A rule consists of an identifier followed by one or more named predicates:

```text
rule_name := predicate_name: expression, predicate_name: expression
```

Every predicate must be satisfied for the rule to pass. Predicates are evaluated in declaration order; evaluation stops at the first failed predicate. The predicate name is included in the rule source to make the condition responsible for a failure identifiable.

### Request fields

| Field | Description |
|---|---|
| `method` | HTTP method, such as `GET`, `POST`, or `DELETE` |
| `path` | Request path, excluding the query string |
| `query` | Parsed query parameters |
| `body` | Parsed JSON request body |
| `body.field` | A field in a JSON object |
| `body.user.id` | A nested field in a JSON object |
| `header(name)` | Retrieve an HTTP header by name; lookup is case-insensitive |

### Operators

| Category | Operators | Purpose |
|---|---|---|
| Equality | `==`, `!=` | Compare values |
| Ordering | `>`, `<`, `>=`, `<=` | Compare numbers or strings of the same type |
| Membership | `in` | Check whether a value belongs to a literal list |
| String | `starts_with` | Check a string prefix |
| Regular expression | `matches` | Match a string against a regular expression |
| Logical | `and`, `or`, `not` | Combine or negate conditions |

The `in` operator accepts a list of literals:

```text
body.role in ["reader", "editor", "admin"]
```

String and regular-expression checks can be written as:

```text
path starts_with "/v1/"
body.email matches "^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}$"
```

`matches` uses match-from-the-start semantics. Use `^` and `$` when the entire string must match the expression.

### Logical expressions

The language supports `and`, `or`, and `not`, as well as parentheses:

```text
method == "POST" and (path == "/v1/users" or path == "/v1/accounts")
```

Operator precedence is `not`, then `and`, then `or`. Logical operators evaluate all operands; they do not short-circuit. A presence check therefore does not prevent another operand from being evaluated.

### Functions

| Function | Description |
|---|---|
| `header(name)` | Retrieve an HTTP header by name |
| `exists(value)` | Check whether a value is present |
| `lower(value)` | Convert a string to lowercase |
| `len(value)` | Return the length of a string, list, or dictionary |
| `int(value)` | Convert a string containing an integer to an integer |

Examples:

```text
exists(header("Authorization"))
lower(body.role) == "admin"
len(body.username) >= 3
int(body.page) > 0
```

Missing values do not satisfy ordinary comparisons. Use `exists()` to test whether a value is present. Function arguments and comparison operands are type-checked; unsupported combinations produce evaluation errors rather than implicit coercions.

### Example rule

```text
create_user :=
    method: method == "POST",
    endpoint: path == "/v1/users",
    content_type: lower(header("Content-Type")) == "application/json",
    authorization: exists(header("Authorization")),
    username_length: len(body.username) >= 3 and len(body.username) <= 32,
    role: body.role in ["reader", "editor", "admin"],
    active: body.active == True
```

This rule checks the request method and path, the content type and authorization headers, the username length, the allowed role values, and a boolean body field. It assumes that the required values are present and have the expected types.

## Resource limits

The parser and evaluator apply limits to input size and evaluation cost.

| Resource | Limit |
|---|---:|
| Raw HTTP request length | 1024 characters |
| DSL rule source length | 512 characters |
| Maximum evaluator recursion depth | 8 levels |
| Regular-expression timeout | 1000 ms |
| Evaluation time budget | 3000 ms |

## Rate limiting

The configured per-scope rates are:

| Scope | Rate |
|---|---:|
| `checks` | 60 requests/minute |
| `playground` | 20 requests/minute |
| `rules` | 30 requests/minute |

The peer-scoped throttle identifies authenticated requests by peer identity. Anonymous requests use the client IP address as the throttle identity.

## Tests

Run the test suite from the project root:

```bash
python -m pytest
```

The test dependencies are listed in `requirements-dev.txt`. The suite covers the DSL parser and evaluator, resource limits, peer authentication, models, serializers, and API views.

## License

This project is licensed under the GNU General Public License v3.0. See [LICENSE](LICENSE) for details.
