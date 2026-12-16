import uuid

from django.core.validators import RegexValidator
from django.db import models

validate_device_name = RegexValidator(
    regex=r"^[a-zA-Z0-9](?:[a-zA-Z0-9._-]{0,30}[a-zA-Z0-9])?\Z",
    message="1-32 chars, starts and ends with a letter or digit; "
            "'.', '_' and '-' allowed only in the middle.",
    code="invalid_device_name",
)


class Device(models.Model):
    """

    """

    device_id = models.UUIDField(primary_key=True)
    peer = models.ForeignKey("peers.Peer", on_delete=models.CASCADE, related_name="devices")
    name = models.CharField(max_length=32, validators=[validate_device_name])
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        """

        """
        constraints = [
            models.UniqueConstraint(
                fields=["peer", "name"],
                condition=models.Q(revoked_at__isnull=True),
                name="unique_active_device_name_per_peer",
            )
        ]


class TrustRequest(models.Model):
    """

    """

    request_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    device_id = models.UUIDField(default=uuid.uuid4, editable=False)
    device_name = models.CharField(max_length=32, validators=[validate_device_name])
    confirmation_code_hash = models.CharField(max_length=64)
    browser_secret_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    session_issued_at = models.DateTimeField(null=True, blank=True)
