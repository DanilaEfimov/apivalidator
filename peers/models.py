"""
peers: clients of the api, identified by an api key
"""

from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone

from apivalidator.peers.keys import HASH_HEX_LENGTH

__all__ = [
    "Peer",
    "validate_peer_name",
]

# 1-32 chars, starts and ends with a letter or digit, '.', '_', '-' only in the middle.
# RegexValidator uses search(), so the anchors are required; \Z (not $) rejects a trailing newline.
# runs on full_clean() / forms / serializers, not on save()
validate_peer_name = RegexValidator(
    regex=r"^[a-zA-Z0-9](?:[a-zA-Z0-9._-]{0,30}[a-zA-Z0-9])?\Z",
    message="1-32 chars, starts and ends with a letter or digit; "
            "'.', '_' and '-' allowed only in the middle.",
    code="invalid_peer_name",
)


class Peer(models.Model):
    """
    a client of the api, identified by an api key.
    name and key material are not meant to change after creation;
    revocation is expressed by revoked_at, not by editing the record.
    the name is unique case-insensitively (see Meta.constraints)
    """

    name = models.CharField(max_length=32, validators=[validate_peer_name], primary_key=True)
    hash = models.CharField(max_length=HASH_HEX_LENGTH)  # hash of the key secret
    prefix = models.CharField(max_length=16, unique=True)  # public key prefix
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)  # None means an active peer

    # DRF permission classes read these from request.user
    is_authenticated = True
    is_anonymous = False

    class Meta:
        """peer names are unique regardless of the case: 'Alice' and 'alice' clash"""
        constraints = [
            models.UniqueConstraint(Lower("name"), name="peer_name_ci_unique"),
        ]

    def __str__(self) -> str:
        """
        :return: the peer name, used in admin and logs
        """
        return self.name

    @property
    def is_active(self) -> bool:
        """
        :return: True if the peer was not revoked, i.e. its key is still valid
        """
        return self.revoked_at is None

    def revoke(self) -> None:
        """marks the peer as revoked; repeated calls keep the first revocation time"""
        if self.revoked_at is None:     # type: ignore[unreachable-code]
            self.revoked_at = timezone.now()
            self.save(update_fields=["revoked_at"])
