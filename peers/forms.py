from django import forms

from apivalidator.peers.models import validate_peer_name


class PeerRegisterForm(forms.Form):
    name = forms.CharField(max_length=32, validators=[validate_peer_name], label="Peer name")
