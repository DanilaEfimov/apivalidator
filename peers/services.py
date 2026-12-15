from django.db import transaction

from apivalidator.peers.models import Peer
from apivalidator.peers.keys import generate_api_key, hash_secret


@transaction.atomic
def create_peer(name: str) -> tuple[Peer, str]:
    """
    Create a new peer and generate an API key for it.

    Only the hash of the API key secret is persisted.

    :param name: name of the peer
    :return: created Peer instance and its full API key
    :raises ValidationError: if the peer data is invalid
    :raises IntegrityError: if a database constraint is violated
    """
    full_key, prefix, secret = generate_api_key()

    peer = Peer(
        name=name,
        prefix=prefix,
        hash=hash_secret(secret),
    )

    peer.full_clean()
    peer.save()

    return peer, full_key
