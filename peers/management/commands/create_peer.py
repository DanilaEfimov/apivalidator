from typing import Any

from django.core.exceptions import ValidationError
from django.core.management import CommandParser
from django.core.management.base import BaseCommand, CommandError
from django.db.utils import IntegrityError

from apivalidator.peers.models import Peer
from apivalidator.peers.keys import generate_api_key, hash_secret


class Command(BaseCommand):
    """
    Create a new peer and generate an API key for it.

    The generated API key is displayed once and should be stored securely.
    Only its hash is persisted in the database.
    """

    help = "Create a peer and generate an API key for it."

    def add_arguments(self, parser: CommandParser) -> None:
        """
        :param parser: argparse parser of the command
        """
        parser.add_argument("who")  # peer name, validated by Peer.full_clean()

    def handle(self, *args: Any, who: str, **options: Any) -> str | None:
        """
        creates the peer and prints its api key once.
        only the hash of the secret is saved
        :param who: peer name
        :raises CommandError: if the name is invalid or already taken
        """
        self.stdout.write(f"started creating a peer named {who}")

        try:
            full_key, prefix, secret = generate_api_key()
            peer = Peer(
                prefix=prefix,
                name=who,
                hash=hash_secret(secret),
            )
            peer.full_clean()
            peer.save()

            self.stdout.write(f"created peer with a key {full_key}")

        except ValidationError as e:
            raise CommandError(f"validation error '{e.code}':\n{e.message_dict}")
        except IntegrityError as e:
            raise CommandError(f"integrity error: {e}")

        success = self.style.SUCCESS(f"the peer '{who}' created successfully")
        self.stdout.write(success)
