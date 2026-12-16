from django.shortcuts import redirect, get_object_or_404
from django.template.response import TemplateResponse
from django.utils import timezone
from django.views.generic.edit import FormView
from django.db import transaction
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import status

from apivalidator.devices.forms import TrustRequestForm
from apivalidator.devices.serializers import (
    TrustRequestApproveSerializer,
    SessionRedeemSerializer,
    DeviceSerializer,
)
from apivalidator.devices.services import (
    create_trust_request,
    approve_trust_request,
    redeem_session
)
from apivalidator.devices.models import Device


class TrustRequestFormView(FormView):
    """
    View for creating a device trust request.
    """
    template_name = "devices/register.html"
    form_class = TrustRequestForm

    def form_valid(self, form):
        """
        Create a trust request after successful form validation.

        :param form: Validated trust request form.
        :return: HTTP response containing the confirmation code.
        """
        trust_request, confirmation_code = create_trust_request(
            device_name=form.cleaned_data["device_name"],
            browser_secret=form.cleaned_data["browser_secret"]
        )

        return TemplateResponse(
            request=self.request,
            template="devices/request_created.html",
            context={
                "confirmation_code": confirmation_code,
                "request_id": trust_request.request_id
            }
        )


class TrustRequestApproveView(APIView):
    """

    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = TrustRequestApproveSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )

        data = serializer.validated_data
        peer = request.user

        verdict, message = approve_trust_request(peer, data["request_id"], data["confirmation_code"])
        return Response({
            "verdict": verdict,
            "message": message
        })


class SessionRedeemView(APIView):
    """
    View for redeeming a device trust request.
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    serializer_class = SessionRedeemSerializer

    def post(self, request):
        """
        Redeem a trust request and issue a browser session.

        :param request: Incoming HTTP request.
        :return: HTTP response containing the operation result.
        """
        serializer = self.serializer_class(data=request.data)

        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )

        data = serializer.validated_data

        with transaction.atomic():
            device, message = redeem_session(
                request_id=data["request_id"],
                browser_secret=data["browser_secret"]
            )

            if device is None:
                return Response(
                    {
                        "verdict": False,
                        "message": message
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            request.session.cycle_key()
            request.session["peer_id"] = str(device.peer_id)
            request.session["device_id"] = str(device.device_id)
            request.session.save()

        return Response({
            "verdict": True,
            "message": "session issued"
        })


class LogoutView(APIView):
    """
    Revoke the current device and terminate its session.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        device_id = request.session.get("device_id")

        if device_id is None:
            request.session.flush()
            return Response(status=status.HTTP_204_NO_CONTENT)

        try:
            device = Device.objects.get(
                pk=device_id,
                peer_id=request.user.pk,
                revoked_at__isnull=True,
            )
        except Device.DoesNotExist:
            request.session.flush()
            return Response(status=status.HTTP_204_NO_CONTENT)

        device.revoked_at = timezone.now()
        device.save(update_fields=["revoked_at"])

        request.session.flush()

        return redirect("login")

class DeviceListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        devices = Device.objects.filter(
            peer=request.user,
            revoked_at__isnull=True,
        ).order_by("-created_at")

        serializer = DeviceSerializer(
            devices,
            many=True,
            context={"request": request},
        )

        return Response(serializer.data)


class DeviceRevokeView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, device_id):
        device = get_object_or_404(
            Device,
            device_id=device_id,
            peer=request.user,
            revoked_at__isnull=True,
        )

        current_device_id = request.session.get("device_id")

        if str(device.device_id) == str(current_device_id):
            return Response(
                {"detail": "You cannot revoke the current device here."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        device.revoked_at = timezone.now()
        device.save(update_fields=["revoked_at"])

        return Response(status=status.HTTP_204_NO_CONTENT)
