from django.db.utils import IntegrityError
from django.template.response import TemplateResponse
from django.views.generic.edit import FormView
from rest_framework.exceptions import ValidationError

from apivalidator.peers.forms import PeerRegisterForm
from apivalidator.peers.services import create_peer


class PeerRegisterFormView(FormView):
    """
    View for registering a new peer.
    """
    template_name = "peers/register.html"
    form_class = PeerRegisterForm

    def form_valid(self, form):
        """
        Create a peer and display its API key.

        :param form: validated registration form
        :return: response containing the generated API key
        """
        try:
            peer, full_key = create_peer(form.cleaned_data["name"])
        except (IntegrityError, ValidationError) as e:
            return self.form_invalid(form)

        return TemplateResponse(
            request=self.request,
            template="peers/peer_created.html",
            context={
                "api_key": full_key
            }
        )
