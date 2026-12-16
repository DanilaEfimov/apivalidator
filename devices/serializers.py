from rest_framework import serializers

from apivalidator.devices.models import Device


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


class DeviceSerializer(serializers.ModelSerializer):
    """

    """
    is_current = serializers.SerializerMethodField()

    class Meta:
        model = Device
        fields = (
            "device_id",
            "name",
            "created_at",
            "last_used_at",
            "is_current",
        )

    def get_is_current(self, obj):
        current_device_id = self.context["request"].session.get("device_id")
        return str(obj.device_id) == str(current_device_id)
