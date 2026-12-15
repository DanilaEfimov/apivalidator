from django.urls import path

from apivalidator.peers.views import PeerRegisterFormView


urlpatterns = [
    path("register", PeerRegisterFormView.as_view(), name="peer-register")
]
