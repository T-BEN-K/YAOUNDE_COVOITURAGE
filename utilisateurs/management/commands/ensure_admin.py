import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Crée ou met à jour le compte administrateur principal à partir des variables d'environnement."

    def handle(self, *args, **options):
        username = os.environ.get("DJANGO_ADMIN_USERNAME", "").strip()
        password = os.environ.get("DJANGO_ADMIN_PASSWORD", "")
        email = os.environ.get("DJANGO_ADMIN_EMAIL", "").strip()

        if not username or not password:
            self.stdout.write("Compte administrateur non modifié: variables absentes.")
            return

        if len(password) < 14:
            raise SystemExit("DJANGO_ADMIN_PASSWORD doit contenir au moins 14 caractères.")

        User = get_user_model()
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                "email": email,
                "role": "ADMINISTRATEUR",
                "is_staff": True,
                "is_superuser": True,
                "is_active": True,
            },
        )
        user.role = "ADMINISTRATEUR"
        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        if email:
            user.email = email
        if not user.check_password(password):
            user.set_password(password)
        user.save()
        self.stdout.write(
            "Compte administrateur créé." if created else "Compte administrateur mis à jour."
        )
