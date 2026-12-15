from rest_framework import serializers


class TrustRequestCreateSerializer(serializers.ModelSerializer):
    """

    """
    device_name = serializers.CharField(max_length=32)
    browser_secret = serializers.CharField()

