
# Checks

The `checks` application implements the rule evaluation workflow in APIValidator.

It allows an authenticated Peer to submit an HTTP request for evaluation against another Peer’s active rules. The result is returned to the requester and persisted as a `CheckEvent`, providing a record of the evaluation and the rule definitions used to produce it.

The application also provides a playground endpoint for testing an individual DSL rule against an HTTP request without creating a persistent check event.

## Responsibilities

The application coordinates three parts of the checking process.

First, it converts a raw HTTP/1.1 request into the internal request representation used by the DSL evaluator. This representation contains the request method, path, query parameters, headers, and, when present, a JSON body.

Second, it retrieves the active rules belonging to the target Peer and evaluates them against the parsed request. The evaluation is performed by the DSL parser and evaluator provided by the `dsl` package.

Finally, it records the outcome together with the original request and a snapshot of the active rule sources. This makes the result available to the requesting Peer independently of subsequent changes to the target's rules.

The `checks` application does not define the rule language or its evaluation semantics. Those responsibilities belong to `dsl`. It provides the application-level workflow that connects HTTP requests, Peers, rules, and evaluation history.

## Check execution

A check is initiated by an authenticated Peer and targets a different Peer. Self-checks are explicitly rejected: the requester cannot evaluate a request against its own rules through this endpoint.

The requester supplies the target Peer identifier and the raw HTTP request. The application validates the input, parses the HTTP message, retrieves the target's active rules, and passes the resulting request representation to the evaluator.

Only rules belonging to the target Peer with `is_active=True` are considered.

The evaluation follows an all-rules-must-pass policy. Each active rule is evaluated against the same parsed request. If a rule is violated, evaluation stops and the result of that violation becomes the check verdict. If every active rule is satisfied, the check succeeds.

A target with no active rules produces a successful verdict. This is an explicit property of the current checking semantics: the absence of active rules does not cause a check to fail. A successful verdict in this case therefore does not imply that any rule was evaluated.

The result consists of a boolean verdict and an explanation supplied by the evaluator. The explanation is stored as JSON in the event's `reason` field.

## Rule snapshot

Each persisted check includes a snapshot of the active rule sources selected for that evaluation.

The snapshot is captured before rule evaluation begins. It therefore contains the source of every active rule considered by the check, including rules that were not reached because an earlier rule was violated.

The snapshot is stored as a list of DSL source strings. It preserves the rule definitions associated with the check even if the corresponding rules are subsequently modified or deactivated.

When the target has no active rules, the snapshot is empty.

The snapshot is intended to provide historical context for an evaluation. It is not a separate copy of the complete Rule model and does not replace the rule management functionality provided by the `rules` application.

## HTTP request parsing

`Checker.parse_raw_http()` converts a raw HTTP/1.1 message into the request representation consumed by the DSL evaluator.

Parsing is performed with `h11`. Both LF and CRLF line endings are accepted; LF-only input is normalized to CRLF before parsing.

The request target is separated into its path and query string. Query parameters are represented as a mapping in which each parameter name maps to a tuple of values. The HTTP method and headers are also included in the resulting request.

A non-empty request body must contain valid JSON. The parsed JSON value is passed to the evaluator as the request body. When no body is present, the internal representation uses `_MISSING` to distinguish an absent body from a JSON value.

Malformed or incomplete HTTP messages and invalid JSON bodies cannot be used for a check.

For the persistent check endpoint, the raw request length is limited by `MAX_REQUEST_LEN`, defined in the `dsl` package. The serializer validates the request before the checking service processes it.

## API

The URL configuration defines two endpoints: `checks` and `playground`. Their full paths depend on the prefix under which this application is included in the project.

### Check events

`POST .../checks`

Creates a check against the active rules of the specified target Peer.

The request body contains two client-supplied fields:

- `target` — the primary key of the Peer whose rules should be evaluated.
- `request` — the raw HTTP/1.1 request to evaluate.

The requester is taken from the authenticated request context. It is never accepted from the request body.

The fields `verdict`, `reason`, and `snapshot` are read-only. Their values are calculated by the application and included in the created event.

`GET .../checks`

Returns the checks initiated by the authenticated Peer, ordered from newest to oldest.

The queryset is scoped to the requester. A Peer cannot use this endpoint to retrieve events initiated by another Peer, even when those events concern the same target.

The API exposes only collection-level read and create operations. It does not provide endpoints for modifying or deleting existing check events.

Both operations require an authenticated Peer and use `PeerScopedRateThrottle` with the `checks` throttle scope.

### Playground

`POST .../playground`

Evaluates one DSL rule against one raw HTTP request without consulting a Peer’s stored rules and without creating a `CheckEvent`.

The request body contains:

- `source` — the DSL source of the rule to evaluate.
- `request` — the raw HTTP/1.1 request to evaluate.

The supplied rule is parsed and evaluated directly. The response contains a boolean `verdict` and a `reason` describing the result.

The playground is intended for isolated rule testing. It does not change stored rules, create check history, or establish an authorization relationship with a target Peer.

The endpoint uses `PeerScopedRateThrottle` with the `playground` throttle scope. Its authentication and permission requirements follow the project's global Django REST Framework configuration; unlike the check endpoint, the view does not declare its own `permission_classes`.

## Data model

The application defines one persistent model: `CheckEvent`.

A CheckEvent represents a single evaluation requested by one Peer against another. It stores a UUID identifier, references to the requester and target, the boolean verdict, the creation timestamp, the evaluator's explanation, the rule snapshot, and the original raw HTTP request.

Both Peer references use `on_delete=PROTECT`. Existing check history therefore prevents the deletion of a Peer referenced by an event.

The model is intended to represent historical events rather than mutable state. In accordance with this purpose, the exposed API provides no update or delete operations for check events.

## Design considerations

The requester and target have distinct roles. The requester initiates an evaluation and receives access to its history. The target supplies the rule set against which the request is evaluated. The target does not need to participate in the checking operation itself.

The verdict is calculated exclusively on the server. Clients cannot supply or override the result, its explanation, or the rule snapshot.

Persisting the original request and the rule sources alongside the result preserves important context about what was evaluated. This is particularly relevant because the target's active rules may change after a check has been completed.

The playground follows a separate execution path because isolated rule evaluation does not require a target Peer or a persistent history record. It reuses the same HTTP parsing and DSL evaluation components without invoking the normal check workflow.
