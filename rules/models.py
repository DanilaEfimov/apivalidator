"""
rules: dsl rules owned by peers (the targets of checks)
"""

from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower

from apivalidator.dsl.limits import LIMITS

__all__ = [
    "Rule",
]

# 1-64 chars, starts with a letter or '_', then letters, digits or '_'.
# RegexValidator uses search(), so the anchors are required; \Z (not $) rejects a trailing newline.
# runs on full_clean() / forms / serializers, not on save()
validate_rule_name = RegexValidator(
    regex=r"\A[a-zA-Z_][a-zA-Z0-9_]{0,63}\Z",
    message="Rule name must be a valid identifier: start with a letter "
            "(a-z, A-Z) or '_', contain only letters, digits and '_', "
            "length 1 to 64 characters.",
    code="invalid_rule_name",
)

# presumption: one rule per request, so a rule may take up to this share of the request length.
# the rest is left for the other request fields (target, dry_run, request data to check).
RULE_LEN_FACTOR = 0.5
MAX_RULE_LEN = int(LIMITS.max_request_len * RULE_LEN_FACTOR)


class Rule(models.Model):
    """
    a dsl rule owned by a peer (the target of checks).
    each peer sees and changes only its own rules.
    the name is unique per owner, case-insensitively (see Meta.constraints)
    """

    name = models.CharField(max_length=64, validators=[validate_rule_name])
    creator = models.ForeignKey("peers.Peer", on_delete=models.CASCADE, related_name="rules")
    source = models.CharField(max_length=MAX_RULE_LEN)  # raw dsl text, parsed by dsl.parse()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)  # inactive rules are skipped by checks

    class Meta:
        """rule names are unique per owner regardless of the case: 'Limit' and 'limit' clash"""
        constraints = [
            models.UniqueConstraint(Lower("name"), "creator", name="rule_name_ci_and_creator_unique")
        ]

    def __str__(self) -> str:
        """
        :return: the dsl source of the rule, used in admin and logs
        """
        return self.source

    def deactivate(self) -> None:
        """turns the rule off and saves; repeated calls are harmless"""
        self.is_active = False
        self.save(update_fields=["is_active", "updated_at"])

    def activate(self) -> None:
        """turns the rule back on and saves"""
        self.is_active = True
        self.save(update_fields=["is_active", "updated_at"])

    def set_source(self, source: str) -> None:
        """
        replaces the dsl text and saves.
        the source is NOT validated here: call dsl.parse() in the serializer first.
        """
        self.source = source
        self.save(update_fields=["source", "updated_at"])
