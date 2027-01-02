import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Crée le compte administrateur uniquement lorsqu'il n'existe pas."

    def handle(self, *args, **options):
        username = os.environ.get("DJANGO_ADMIN_USERNAME", "").strip()
        password = os.environ.get("DJANGO_ADMIN_PASSWORD", "")
        email = os.environ.get("DJANGO_ADMIN_EMAIL", "").strip()

        if not username or not password:
            self.stdout.write("Compte administrateur non modifié: variables absentes.")
            return

        User = get_user_model()
        user = User.objects.filter(username=username).first()
        if user is not None:
            self.stdout.write(
                "Compte administrateur existant conservé sans modification."
            )
            return

        if len(password) < 14:
            raise CommandError(
                "DJANGO_ADMIN_PASSWORD doit contenir au moins 14 caractères."
            )

        User.objects.create_superuser(
            username=username,
            email=email,
            password=password,
            role=User.Role.ADMINISTRATEUR,
        )
        self.stdout.write("Compte administrateur créé.")
