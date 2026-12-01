"""
"""
import hmac, hashlib
import secrets

from django.conf import settings

HASH_ALGO = hashlib.sha256
HASH_HEX_LENGTH = len(HASH_ALGO().hexdigest())


def hash_secret(secret: str) -> str:
    """
    generates sha256 hash. It's required by a constant hash length constraint
    :param secret:
    :return:
    """
    return hmac.new(
        settings.API_KEY_PEPPER.encode(),
        secret.encode(),
        HASH_ALGO,
    ).hexdigest()


DUMMY_HASH = HASH_ALGO(b"dummy").hexdigest()
SEPARATOR = ":"


def generate_api_key() -> tuple[str, str, str]:
    """

    :return:
    """
    prefix = secrets.token_hex(8)
    secret = secrets.token_urlsafe(32)
    full_key = f"{prefix}{SEPARATOR}{secret}"
    return full_key, prefix, secret
