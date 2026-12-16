# Rules

The `rules` package manages DSL validation rules owned by peers. It provides the API for creating, retrieving, updating, and deleting rules, as well as validating rule definitions before they are stored.

Each rule belongs to a single peer. Peers can access and modify only their own rules. Rules can be activated or deactivated without being deleted.

## Responsibilities

The package is responsible for:

- Managing rule records and their ownership.
- Enforcing rule naming constraints.
- Validating DSL source code before persistence through the API.
- Exposing CRUD operations through a REST API.
- Restricting rule visibility and modifications to the owning peer.
- Supporting rule activation and deactivation.

DSL parsing and syntax analysis are delegated to the `dsl` package. The actual evaluation of rules against HTTP requests is handled by the `checks` package.

## Package structure

| File or directory | Responsibility |
|---|---|
| `models.py` | Rule database model and state management |
| `checker.py` | DSL source validation |
| `serializers.py` | API input validation and model serialization |
| `views.py` | Rule REST API and access control |
| `urls.py` | API route registration |
| `tests/` | Model, checker, and serializer tests |
| `migrations/` | Database schema migrations |

## Data model

The package defines the `Rule` Django model.

Each rule contains the following fields:

| Field | Type | Description |
|---|---|---|
| `id` | Integer | Primary key |
| `name` | String | Rule identifier, up to 64 characters |
| `creator` | Foreign key | Peer that owns the rule |
| `source` | String | Raw DSL source code |
| `created_at` | DateTime | Creation timestamp |
| `updated_at` | DateTime | Last modification timestamp |
| `is_active` | Boolean | Whether the rule participates in validation |

The `creator` field references `peers.Peer`. Deleting a peer also deletes its rules through the `CASCADE` relationship.

### Naming constraints

Rule names must satisfy the following requirements:

- Length between 1 and 64 characters.
- Must start with a letter (`a-z`, `A-Z`) or an underscore.
- May contain only letters, digits, and underscores.

Names are unique within each peer, regardless of case. For example, `AccessRule` and `accessrule` cannot coexist under the same owner.

Case-insensitive uniqueness is enforced by a database constraint using `Lower("name")` and `creator`.

The serializer also checks for duplicate names before saving. This provides a readable API validation error for ordinary duplicate submissions, while the database constraint remains the final guarantee of uniqueness.

### Rule state management

The model provides three methods for changing rule state or content:

| Method | Description |
|---|---|
| `activate()` | Activates the rule and saves the change |
| `deactivate()` | Deactivates the rule and saves the change |
| `set_source(source)` | Replaces the DSL source and saves the change |

Calling `deactivate()` repeatedly is harmless. The method always leaves the rule inactive.

The `set_source()` method does not validate DSL syntax. Callers must validate the source before invoking it.

Inactive rules remain stored in the database but are skipped during request validation.

The activation state can also be modified through the REST API using the writable `is_active` serializer field.

### Activation and deactivation

Rules can be temporarily disabled without deleting their definitions. This allows peers to control which rules participate in request validation while preserving their configuration.

The following terminal examples demonstrate rule deactivation and its effect on subsequent validation checks.

![Rule deactivation](screenshots/rule_deactivating.png)

![Validation check with a deactivated rule](screenshots/deactivated_rule_check.png)

## DSL source validation

The `SourceChecker` class provides a single entry point for validating raw DSL source code.

```python
from apivalidator.rules.checker import SourceChecker

verdict = SourceChecker.check(source)

if verdict.is_valid:
    rule = verdict.rule
else:
    print(verdict.what)
```

Validation consists of two stages:

1. **Length validation.** The source is checked against `LIMITS.max_rule_len` from the `dsl` package.
2. **Syntax validation.** The source is passed to `dsl.parser.parse()`.

The checker returns a `Verdict` object:

| Field | Type | Description |
|---|---|---|
| `is_valid` | Boolean | Whether the source is valid |
| `what` | String | Human-readable error description |
| `line` | Integer or null | Error line, when available |
| `column` | Integer or null | Error column, when available |
| `rule` | AST Rule or null | Parsed rule, available when valid |

For syntax errors, the checker preserves the error message and source position. For length violations, it returns an error description without a line or column.

Expected syntax and length errors are represented through the returned `Verdict` rather than propagated as exceptions.

The parsed AST is used to establish that the source is syntactically valid. The `Rule` model stores the original source text, not the parsed AST.

## Serialization and validation

`RuleSerializer` is responsible for translating between JSON representations and `Rule` model instances.

The serializer exposes the following fields:

| Field | Access | Description |
|---|---|---|
| `id` | Read-only | Rule identifier |
| `name` | Read/write | Rule name |
| `source` | Read/write | DSL source |
| `is_active` | Read/write | Activation state |
| `created_at` | Read-only | Creation timestamp |
| `updated_at` | Read-only | Modification timestamp |

Validation is performed at two levels.

### Field-level validation

The `validate_source()` method delegates DSL validation to `SourceChecker`.

The serializer also applies the model field's basic type and maximum-length validation before invoking this method.

Invalid source code produces a serializer validation error. Syntax errors include the line and column of the error when available.

### Object-level validation

The `validate()` method checks whether another rule belonging to the authenticated peer already uses the requested name.

Name comparison is case-insensitive. During updates, the current instance is excluded from the duplicate lookup, allowing a rule to retain its existing name.

Access control and ownership assignment are not handled by the serializer. These responsibilities belong to the view layer.

## REST API

The package exposes a REST API through `RuleViewSet`, implemented using Django REST Framework's `ModelViewSet`.

The router is configured without trailing slashes.

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/rules` | List the authenticated peer's rules |
| `POST` | `/rules` | Create a rule |
| `GET` | `/rules/{id}` | Retrieve a rule |
| `PUT` | `/rules/{id}` | Replace a rule |
| `PATCH` | `/rules/{id}` | Partially update a rule |
| `DELETE` | `/rules/{id}` | Delete a rule |

All endpoints require authentication.

### Ownership and access control

The viewset restricts the queryset to rules owned by the authenticated peer:

```python
RuleModel.objects.filter(
    creator=self.request.user
).order_by("id")
```

Consequently:

- A peer can list only its own rules.
- A peer can retrieve and modify only its own rules.
- A peer cannot delete another peer's rules.
- Newly created rules are automatically assigned to the authenticated peer.

The `creator` field is assigned server-side during creation and is not exposed as a writable serializer field.

### Request throttling

The viewset uses `PeerScopedRateThrottle` with the `rules` throttle scope.

This applies the project's peer-scoped request throttling mechanism to rule operations. The corresponding rate configuration is maintained outside this package.

### Example: deactivating a rule

A peer can deactivate one of its rules using a partial update:

```http
PATCH /rules/{id}
Content-Type: application/json
AV-API-Key: <your-api-key>

{
    "is_active": false
}
```

The rule remains stored in the database but is excluded from subsequent request validation.

## Validation examples

Rules define the conditions applied to incoming HTTP requests. Their evaluation results are returned by the `checks` package.

The following terminal captures demonstrate two possible validation outcomes when checks are submitted against peer-owned rules.

![Successful validation check](screenshots/passed_check.png)

![Non-passing validation check](screenshots/non-passed_check.png)

These examples illustrate the interaction between stored rules and the request validation process. The check execution logic itself belongs to the `checks` package.

## Tests

The package tests are located in the `tests/` directory.

| Test file | Coverage |
|---|---|
| `test_rule_model.py` | Rule model behavior and constraints |
| `test_rule_checker.py` | DSL source validation and error handling |
| `test_rule_serializer.py` | Serialization and input validation |

Run the package tests from the project root:

```bash
pytest rules/tests -v
```

The tests cover the main responsibilities of the package independently of the HTTP request evaluation subsystem.
