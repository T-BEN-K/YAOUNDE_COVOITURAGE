import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Crée ou met à jour le compte administrateur principal à partir des variables d'environnement."

    def add_arguments(self, parser):
        parser.add_argument(
            "--verify-only",
            action="store_true",
            help="Vérifie l'administrateur sans modifier la base.",
        )

    def handle(self, *args, **options):
        username = os.environ.get("DJANGO_ADMIN_USERNAME", "").strip()
        password = os.environ.get("DJANGO_ADMIN_PASSWORD", "")
        email = os.environ.get("DJANGO_ADMIN_EMAIL", "").strip()

        if not username or not password:
            self.stdout.write("Compte administrateur non modifié: variables absentes.")
            return

        User = get_user_model()
        user = User.objects.filter(username=username).first()
        password_matches_existing_user = (
            user is not None and user.check_password(password)
        )
        if len(password) < 14 and not password_matches_existing_user:
            raise SystemExit("DJANGO_ADMIN_PASSWORD doit contenir au moins 14 caractères.")

        if options["verify_only"]:
            if user is None:
                self.stdout.write("status=missing")
                return
            self.stdout.write(
                "status=ok"
                if (
                    user.check_password(password)
                    and user.is_active
                    and user.is_staff
                    and user.is_superuser
                    and getattr(user, "role", "") == "ADMINISTRATEUR"
                )
                else "status=incorrect"
            )
            self.stdout.write(
                "details="
                + str(
                    {
                        "username_matches": user.username == username,
                        "password_matches": user.check_password(password),
                        "active": user.is_active,
                        "staff": user.is_staff,
                        "superuser": user.is_superuser,
                        "role": getattr(user, "role", ""),
                    }
                )
            )
            return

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
