"""
checks: history of checks that one peer requested about another
"""
import uuid

from django.db import models

from apivalidator.dsl.limits import MAX_REQUEST_LEN


class CheckEvent(models.Model):
    """
    a single check: who asked, about whom and what the answer was.
    meant to be append-only: records are not edited or deleted
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    requester = models.ForeignKey("peers.Peer", on_delete=models.PROTECT, related_name="requested")
    target = models.ForeignKey("peers.Peer", on_delete=models.PROTECT, related_name="received")
    verdict = models.BooleanField(default=False)
    timestamp = models.DateTimeField(auto_now_add=True)
    reason = models.JSONField(null=True)
    snapshot = models.JSONField(default=list)
    request = models.CharField(max_length=MAX_REQUEST_LEN)
