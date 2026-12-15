import hashlib
import secrets
import string
import hmac

from apivalidator.devices.models import TrustRequest
from apivalidator.config import settings

TRUST_REQUEST_TTL = 300  # in seconds


def generate_confirmation_code(length=6):
    """

    :param length:
    :return:
    """
    alphabeet = string.ascii_letters + string.digits
    return ''.join(secrets.choice(alphabeet) for _ in range(length))


def create_trust_request(device_name: str, browser_secret: str) -> tuple[TrustRequest, str]:
    """

    :param device_name:
    :param browser_secret:
    :return:
    """
    confirmation_code = generate_confirmation_code()
    confirmation_hash = hmac.new(
        settings.SECRET_KEY.encode(),
        confirmation_code.encode(),
        hashlib.sha256).hexdigest()
    browser_secret_hash = hashlib.sha256(browser_secret.encode()).hexdigest()
    trust_request = TrustRequest.objects.create(device_name=device_name,
                        confirmation_code_hash=confirmation_hash,
                        browser_secret_hash=browser_secret_hash)
    return trust_request, confirmation_code
