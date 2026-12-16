# Peers

The `peers` package manages API clients and their authentication credentials. A peer represents an independent API client identified by its name and API key.

Each peer has its own identity and credentials. API keys are generated during registration, while only their secret hashes are stored in the database.

The package provides peer registration, API key generation, credential verification, and peer revocation.

## Responsibilities

The package is responsible for:

- Creating and managing peer identities.
- Generating API keys for newly registered peers.
- Hashing API key secrets before database storage.
- Authenticating API requests using the `AV-API-Key` header.
- Rejecting invalid and revoked credentials.
- Supporting peer registration through a web form.
- Providing a service interface for peer creation.

The package does not implement rule management or request validation. These operations are handled by the `rules` and `checks` packages.

## Package structure

| File or directory | Responsibility |
|---|---|
| `models.py` | Peer database model and revocation state |
| `keys.py` | API key generation and secret hashing |
| `authentication.py` | DRF authentication backend |
| `services.py` | Peer creation service |
| `forms.py` | Peer registration form |
| `views.py` | Peer registration view |
| `urls.py` | Registration route configuration |
| `management/` | Django management commands |
| `templates/` | Peer registration and creation templates |
| `static/` | Package static assets |
| `tests/` | Peer-related tests |
| `migrations/` | Database schema migrations |
| `screenshots/` | Documentation screenshots |

## Data model

The package defines the `Peer` Django model.

Each peer contains the following fields:

| Field | Type | Description |
|---|---|---|
| `name` | String | Peer identifier and primary key |
| `hash` | String | HMAC-SHA256 hash of the API key secret |
| `prefix` | String | Public API key prefix |
| `created_at` | DateTime | Peer creation timestamp |
| `revoked_at` | DateTime or null | Credential revocation timestamp |

The `name` field is the primary key. Peer names are unique regardless of case.

The `prefix` field is also unique and is used to locate the peer during API key authentication.

### Naming constraints

Peer names must satisfy the following requirements:

- Length between 1 and 32 characters.
- Must start and end with a letter or digit.
- Letters, digits, periods, underscores, and hyphens are allowed.
- Periods, underscores, and hyphens are allowed only between alphanumeric characters.

For example, `api-client`, `client_01`, and `service.v2` are valid names.

Names are unique case-insensitively. For example, `Client` and `client` cannot coexist.

### Peer revocation

A peer is considered active when its `revoked_at` field is null.

The model exposes the `is_active` property to represent this state:

```python
peer.is_active
```

The `revoke()` method marks the peer as revoked by setting `revoked_at` to the current timestamp.

Revocation is idempotent: repeated calls do not overwrite the original revocation timestamp.

Revoked peers cannot authenticate API requests. Their database records are preserved.

## API keys

API keys are generated using the `generate_api_key()` function from `keys.py`.

A key consists of two parts:

```text
<prefix>:<secret>
```

The prefix is public and is used to locate the corresponding peer. The secret is the authentication credential and must be kept confidential.

### Key generation

The generation process uses Python's `secrets` module:

- The prefix is generated using `secrets.token_hex(8)`, producing 16 hexadecimal characters.
- The secret is generated using `secrets.token_urlsafe(32)`, providing approximately 256 bits of random entropy.
- The full key is constructed by joining both parts with a colon.

The generation function returns three values:

```python
full_key, prefix, secret = generate_api_key()
```

The full key is returned to the caller, while the prefix and secret are used to create the database record.

### Secret hashing

The secret is never stored in plaintext.

The `hash_secret()` function computes an HMAC-SHA256 digest using `settings.API_KEY_PEPPER` as the key.

```python
hash_secret(secret)
```

The resulting hexadecimal digest is stored in the `Peer.hash` field.

The public prefix is stored separately in `Peer.prefix`.

The pepper must remain consistent between key generation and authentication. Changing it invalidates previously issued API keys because their stored hashes can no longer be reproduced.

### Key disclosure

The complete API key is returned only during peer creation.

The registration view passes the generated key to the peer creation template so that it can be displayed to the owner.

The application stores only the secret hash. The original secret cannot be retrieved from the database.

The owner must save the generated key securely. Once the registration response is lost, the original key cannot be recovered.

## Configuration

API key hashing requires the `API_KEY_PEPPER` Django setting.

It must be configured before generating or authenticating API keys.

The pepper should be a sufficiently long, randomly generated secret and must not be committed to the repository.

Keep the same value across application restarts and deployments that share the same peer database. Changing it invalidates all previously issued API keys.

The following screenshot illustrates the environment variable configuration used by the project.

![API key environment configuration](screenshots/api_keys.png)

Other application settings are managed by the main Django configuration and are not specific to this package.

## Peer creation

The `services.py` module provides the `create_peer()` service.

It is responsible for generating credentials, validating peer data, and persisting the new record.

```python
from apivalidator.peers.services import create_peer

peer, api_key = create_peer("api-client")
```

The service performs the following operations:

1. Generates a new API key.
2. Extracts its prefix and secret.
3. Computes the secret hash.
4. Creates a `Peer` instance.
5. Validates the instance using `full_clean()`.
6. Saves the peer to the database.
7. Returns the created peer and the complete API key.

The operation is wrapped in a database transaction.

The service returns:

| Value | Description |
|---|---|
| `Peer` | Newly created peer instance |
| `api_key` | Complete API key, available for initial disclosure |

The service can raise validation errors when peer data is invalid and database integrity errors when a database constraint is violated.

## Authentication

The package provides `PeerAuthentication`, a custom Django REST Framework authentication backend.

It extracts the API key from the `AV-API-Key` request header.

Example:

```http
GET /rules
AV-API-Key: <prefix>:<secret>
```

### Authentication process

Authentication consists of the following steps:

1. Reads the `AV-API-Key` header.
2. Splits the key into its public prefix and secret.
3. Locates a candidate peer using the prefix.
4. Computes the HMAC-SHA256 hash of the supplied secret.
5. Compares the computed hash with the stored hash.
6. Checks whether the peer has been revoked.
7. Returns the authenticated peer.

The authentication backend returns the peer as the authenticated request user:

```python
return peer, None
```

This allows the rest of the application to use `request.user` for peer identity and ownership checks.

The `Peer` model provides the `is_authenticated` and `is_anonymous` attributes expected by Django REST Framework permission classes.

### Constant-time comparison

Secret hashes are compared using `hmac.compare_digest()`.

This avoids comparisons whose execution time depends on the position of the first differing character.

When a prefix does not match any peer, the authentication backend performs a comparison against a dummy hash before rejecting the request. This reduces timing differences that could otherwise reveal whether a public prefix exists.

### Authentication errors

A missing API key header causes the authentication backend to return `None`, leaving the request anonymous.

An incorrect secret, unknown prefix, or revoked peer results in an `AuthenticationFailed` exception.

These failures use the same error message:

```text
Invalid or missing API key
```

The authentication backend also provides the `AV-API-Key` authentication challenge header through `authenticate_header()`.

Protected endpoints reject anonymous requests through their permission configuration.

## Registration

The package provides a web-based peer registration flow.

`PeerRegisterForm` validates the requested peer name using the same name validator as the `Peer` model.

`PeerRegisterFormView` handles form submission and delegates peer creation to the `create_peer()` service.

The registration process uses two templates:

| Template | Responsibility |
|---|---|
| `peers/register.html` | Peer registration form |
| `peers/peer_created.html` | Displays the generated API key |

The registration URL is configured as `register` without a trailing slash. Its final application URL depends on where `peers.urls` is included in the main URL configuration.

## Tests

The package tests are located in the `tests/` directory.

Run the package tests from the project root:

```bash
pytest peers/tests -v
```

The tests cover peer-related functionality, including model behavior, key generation, and authentication.