from rest_framework import serializers

from apivalidator.rules.models import Rule as RuleModel
from apivalidator.rules.checker import SourceChecker

__all__ = [
    "RuleSerializer",
]


class RuleSerializer(serializers.ModelSerializer):
    """
    translates rules between json and the Rule model.
    validates input only (shape, limits, dsl syntax); access control and
    business logic live in the views and services
    """

    class Meta:
        model = RuleModel
        fields = ["name", "source", "is_active", "created_at", "updated_at"]
        read_only_fields = ["created_at", "updated_at"]

    @staticmethod
    def validate_source(value: str) -> str:
        """
        drf calls this hook automatically for the "source" field,
        after the basic checks (type, max_length) have passed.

        :param value: raw dsl text from the request
        :return: the same text if it is a valid rule
        :raises serializers.ValidationError: with a readable message, drf turns it into http 400
        """
        verdict = SourceChecker.check(value)
        if not verdict.is_valid:
            message = verdict.what
            if verdict.line is not None:
                message += f" (line {verdict.line}, column {verdict.column})"
            raise serializers.ValidationError(message)
        return value
