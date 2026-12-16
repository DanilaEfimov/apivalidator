from django.core.exceptions import ValidationError
from django.utils import timezone

from rest_framework.authentication import (
    BaseAuthentication,
    SessionAuthentication,
)
from rest_framework.exceptions import AuthenticationFailed

from apivalidator.devices.models import Device


class DeviceSessionAuthentication(BaseAuthentication):
    """
    Authenticate a device using its Django session.
    """

    def authenticate(self, request):
        """
        Authenticate a request using session data.

        :param request: Incoming HTTP request.
        :return: Authenticated Peer and Device, or None.
        """
        peer_name = request.session.get("peer_id")
        device_id = request.session.get("device_id")

        # No device session: allow other authentication methods.
        if peer_name is None and device_id is None:
            return None

        if peer_name is None or device_id is None:
            raise AuthenticationFailed("incomplete device session")

        try:
            device = Device.objects.select_related("peer").get(
                pk=device_id,
                peer_id=peer_name
            )
        except (Device.DoesNotExist, ValidationError, ValueError):
            raise AuthenticationFailed("invalid device session")

        peer = device.peer

        if device.revoked_at is not None:
            raise AuthenticationFailed("device has been revoked")

        if peer.revoked_at is not None:
            raise AuthenticationFailed("peer has been revoked")

        # Enforce CSRF protection for session-authenticated requests.
        SessionAuthentication().enforce_csrf(request)

        device.last_used_at = timezone.now()
        device.save(update_fields=["last_used_at"])

        return peer, device
