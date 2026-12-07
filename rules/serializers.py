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
        fields = ["name", "source", "is_active", "created_at", "updated_at", "id"]
        read_only_fields = ["created_at", "updated_at", "id"]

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

    def validate(self, attrs: dict) -> dict:
        """
        object-level validation: runs after every single field has passed its own checks.
        drf cannot see the case-insensitive db constraint (Lower), so the duplicate
        check is done here, to answer 400 instead of failing with IntegrityError (500)
        """
        name = attrs.get("name")
        if name is None:
            return attrs

        creator = self.context["request"].user
        same_name = RuleModel.objects.filter(creator=creator, name__iexact=name)    # iexact - insensetive exact
        if self.instance is not None:    # instance is the first given arg to serializer
            same_name = same_name.exclude(pk=self.instance.pk)

        if same_name.exists():  # page 400
            raise serializers.ValidationError({"name": "a rule with this name already exists"})
        return attrs

