
from rest_framework import permissions, viewsets

from apivalidator.common.throttling import PeerScopedRateThrottle
from apivalidator.rules.models import Rule as RuleModel
from apivalidator.rules.serializers import RuleSerializer

__all__ = [
    "RuleViewSet",
]


class RuleViewSet(viewsets.ModelViewSet):
    """
    crud over /rules for the authenticated peer: list, create, retrieve,
    update, partial_update, destroy (all provided by ModelViewSet).
    """

    serializer_class = RuleSerializer
    permission_classes = [permissions.IsAuthenticated]

    throttle_classes = [PeerScopedRateThrottle]
    throttle_scope = "rules"

    def get_queryset(self):
        """
        the visibility scope of the caller: only the rules they created.
        :return: queryset of the caller's rules, ordered for stable pagination
        """
        return RuleModel.objects.filter(creator=self.request.user).order_by("id")

    def perform_create(self, serializer):
        """
        called by create() after the client data has passed validation.
        :param serializer: validated RuleSerializer built by create()
        :return: None, the saved rule is available as serializer.instance
        """
        serializer.save(creator=self.request.user)
