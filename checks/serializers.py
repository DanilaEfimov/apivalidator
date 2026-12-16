"""
serializers of the checks api
"""
import h11
from rest_framework import serializers

from apivalidator.checks.models import CheckEvent as CheckEventModel
from apivalidator.dsl.limits import MAX_REQUEST_LEN
from apivalidator.checks.services import Checker


class CheckEventSerializer(serializers.ModelSerializer):
    """
    input: target, request (raw http text to be checked)
    output: target, verdict, reason, snapshot, request
    requester is not taken from the request body, the view passes it to save()
    """

    class Meta:
        """fields: everything the api exposes; read_only_fields: set by the server only"""
        model = CheckEventModel
        fields = ["target", "verdict", "reason", "snapshot", "request"]
        read_only_fields = ["verdict", "reason", "snapshot"]
        # raw http ends with an empty line, DRF must not trim it
        extra_kwargs = {"request": {"trim_whitespace": False}}

    def validate_target(self, value):
        """
        forbids a peer to check a request against its own rules
        :param value: the target peer, already resolved from its primary key
        :return: value unchanged
        :raises serializers.ValidationError: if the target is the requester
        """
        if value.pk == self.context["request"].user.pk:
            raise serializers.ValidationError("target can not match a requester")
        return value

    @staticmethod
    def validate_request(value):
        """
        checks that the text is a short, well-formed http request.
        the parsed result is thrown away here: the view parses the text again
        :param value: raw http request text from the client
        :return: value unchanged
        :raises serializers.ValidationError: if the text is too long or can not be parsed
        """
        if len(value) > MAX_REQUEST_LEN:
            raise serializers.ValidationError(f"request exceeds the maximum length ({MAX_REQUEST_LEN})")
        try:
            Checker.parse_raw_http(value)
        except (ValueError, h11.ProtocolError) as e:
            raise serializers.ValidationError(f"invalid http request: {e}")
        return value


class PlaygroundSerializer(serializers.Serializer):
    """

    """
    source = serializers.CharField(trim_whitespace=False)
    request = serializers.CharField(trim_whitespace=False)
