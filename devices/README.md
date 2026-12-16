
# Devices

The `devices` application implements a passwordless device trust mechanism for APIValidator.

It allows a Peer to authorize a browser as a trusted device. Once authorized, the browser receives a Django session that can be used to access the web interface without repeatedly providing an API key.

The application treats device registration as an explicit authorization process. Possession of a browser session alone is not sufficient to establish trust: a new device must first be approved by an already authenticated Peer.

## Trust model

APIValidator distinguishes between a Peer and the devices associated with it.

A Peer represents an API client identity. A Device represents a particular browser authorized to act on behalf of that Peer through the web interface.

The distinction is important: registering a device does not create a new Peer, nor does it grant the device an independent identity. The device inherits the authorization context of its Peer.

Device registration therefore requires two independent pieces of information:

- A confirmation code displayed by the browser requesting registration.
- An authenticated Peer capable of approving that request.

The browser generates a secret before submitting the registration form. This secret is retained by the browser and is used later to redeem the approved request. Only its SHA-256 hash is stored in the database.

The confirmation code is generated independently and stored as an HMAC-SHA256 digest using Django's `SECRET_KEY`. The raw code is returned to the requesting browser for display, but is never persisted.

This separation ensures that approving a request and redeeming it are distinct operations. Approval establishes authorization; redemption proves that the browser completing the process possesses the original browser secret.

## Registration protocol

Device registration consists of three stages.

### 1. Creating a trust request

A browser submits its device name and generated browser secret to:

`POST /devices/register/`

The application validates the submitted form, creates a `TrustRequest`, and generates a six-digit confirmation code.

Each request contains a unique request identifier and a device identifier generated before approval. The request also records its creation time.

The confirmation code is displayed to the user and must be provided to an authenticated Peer through the approval endpoint.

Pending requests have a limited lifetime of five minutes.

### 2. Approving the request

An authenticated Peer submits the request identifier and confirmation code:

`POST /devices/approve/`

The application verifies that the request exists, has not already been approved, has not expired, and contains the expected confirmation code.

If verification succeeds, a new Device is created and associated with the authorizing Peer. The request is then marked as approved.

The operation is performed inside a database transaction. The request is locked during processing to prevent concurrent approvals from creating multiple devices for the same request.

An active device name must be unique within its Peer. A previously revoked device does not permanently reserve its name.

### 3. Redeeming the request

After approval, the original browser submits its request identifier and browser secret:

`POST /devices/redeem/`

The application verifies the browser secret, approval state, request lifetime, and the current status of both the device and its Peer.

If all checks succeed, the request is marked as redeemed and a Django session is issued.

The session contains two identifiers:

- `peer_id` — the identity of the associated Peer.
- `device_id` — the identity of the authorized Device.

The session key is rotated before the new session data is saved.

A trust request can issue a session only once. This prevents the same approval from being reused to establish additional browser sessions.

## Session authentication

`DeviceSessionAuthentication` authenticates requests using the device identifiers stored in the Django session.

Authentication succeeds only if the corresponding Device exists, belongs to the expected Peer, and neither the Device nor the Peer has been revoked.

The authentication class also enforces CSRF protection for session-authenticated requests.

On successful authentication, the device's `last_used_at` timestamp is updated.

Requests without device session data are not rejected by this authentication class. They are left available for other authentication mechanisms configured in the project.

## Device management

Authenticated Peers can retrieve their active devices and revoke devices they no longer trust.

`GET /devices/` returns the active devices associated with the authenticated Peer. The response includes the device identifier, name, creation time, last usage time, and whether the device corresponds to the current session.

`DELETE /devices/<device_id>/` revokes a selected device.

A device cannot revoke itself through this endpoint. This restriction prevents the current session from being invalidated accidentally during device management.

The current device can instead terminate its session through:

`POST /devices/logout/`

This operation revokes the current device and flushes the Django session.

Revocation is permanent for the particular device record. A revoked device cannot authenticate again, even if its browser still possesses an otherwise valid session cookie.

## Security considerations

The trust mechanism is based on explicit authorization rather than the assumption that possession of a session cookie implies legitimate access.

The confirmation code and browser secret serve different purposes. The confirmation code demonstrates that the registration request was approved by an authenticated Peer, while the browser secret binds the subsequent redemption to the browser that originally created the request.

Neither value is stored in plaintext. Constant-time digest comparison is used when verifying both values.

Database transactions and row-level locking are used to protect approval and redemption against concurrent requests. The request lifecycle also prevents repeated approval and session issuance.

Device revocation is checked during authentication, not merely when the session is created. Consequently, revoking a device invalidates its authorization even if the browser retains its session cookie.

Trust is therefore not treated as an indefinite property of a browser. It remains conditional on the continued authorization of both the device and its associated Peer.

## Data models

The application defines two models.

**Device** represents a browser authorized by a Peer. It stores the device identifier, name, creation time, last usage time, and revocation timestamp.

**TrustRequest** represents an attempt to register a new device. It stores the identifiers required by the registration protocol, the hashes of both secrets, and timestamps describing the request lifecycle.

A trust request is temporary protocol state. A Device is the persistent record of an established authorization relationship.

## Screenshots

The following screenshot illustrates the confirmation code displayed during device registration.

![Device registration confirmation code](screenshots/confirmation_code.png)
