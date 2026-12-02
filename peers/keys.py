"""
helpers for api keys: generation of a new key and hashing of its secret.
a key looks like '<prefix>:<secret>'. the prefix is public and is used to
find the peer, the secret is shown once and only its hash is stored
"""
import hmac, hashlib
import secrets

from django.conf import settings

HASH_ALGO = hashlib.sha256
HASH_HEX_LENGTH = len(HASH_ALGO().hexdigest())  # length of a hex digest, used as max_length of Peer.hash


def hash_secret(secret: str) -> str:
    """
    hashes the secret part of an api key with HMAC-SHA256,
    using settings.API_KEY_PEPPER as the key.
    the result always has the same length (HASH_HEX_LENGTH) and is ascii-only,
    so it is safe for hmac.compare_digest whatever the client sent.
    the pepper must be the same when a key is created and when it is checked:
    changing it invalidates all issued keys
    :param secret: secret part of the key, not the whole key
    :return: hex digest
    """
    return hmac.new(
        settings.API_KEY_PEPPER.encode(),
        secret.encode(),
        HASH_ALGO,
    ).hexdigest()


# placeholder to compare with when the prefix is unknown. it is a plain hash,
# not a peppered one: only its format (hex, same length) matters here.
# can not be computed with hash_secret at import time, settings may not be ready
DUMMY_HASH = HASH_ALGO(b"dummy").hexdigest()
SEPARATOR = ":"  # splits prefix and secret in the key; never occurs in either of them


def generate_api_key() -> tuple[str, str, str]:
    """
    generates a new api key.
    the secret is returned as is (not hashed): hash it with hash_secret before storing.
    the full key must be shown to the owner once and never stored
    :return: (full_key, prefix, secret), full_key is '<prefix>:<secret>'
    """
    prefix = secrets.token_hex(8)       # 16 hex chars, fits Peer.prefix (max_length=16)
    secret = secrets.token_urlsafe(32)  # ~256 bits, alphabet has no ':'
    full_key = f"{prefix}{SEPARATOR}{secret}"
    return full_key, prefix, secret
