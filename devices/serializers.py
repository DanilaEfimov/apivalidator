from rest_framework import serializers


class TrustRequestCreateSerializer(serializers.Serializer):
    """

    """
    device_name = serializers.CharField(max_length=32)
    browser_secret = serializers.CharField()


class TrustRequestApproveSerializer(serializers.Serializer):
    """

    """
    request_id = serializers.UUIDField()
    confirmation_code = serializers.CharField()


class SessionRedeemSerializer(serializers.Serializer):
    """

    """
    request_id = serializers.UUIDField()
    browser_secret = serializers.CharField()
