import os

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection


class Command(BaseCommand):
    help = "Réinitialise explicitement une base PostgreSQL, puis applique les migrations."

    def add_arguments(self, parser):
        parser.add_argument(
            "--confirm",
            action="store_true",
            help="Confirme la suppression définitive de toutes les données.",
        )

    def handle(self, *args, **options):
        if not options["confirm"]:
            raise CommandError("Utilisez --confirm pour réinitialiser la base.")
        if os.environ.get("DJANGO_RESET_DATABASE") != "YES":
            raise CommandError(
                "Définissez DJANGO_RESET_DATABASE=YES pour autoriser la réinitialisation."
            )
        if connection.vendor != "postgresql":
            raise CommandError(
                "Cette commande de réinitialisation accepte uniquement PostgreSQL."
            )

        with connection.cursor() as cursor:
            cursor.execute("DROP SCHEMA public CASCADE")
            cursor.execute("CREATE SCHEMA public")
            cursor.execute("GRANT ALL ON SCHEMA public TO public")

        call_command("migrate", interactive=False)
        call_command("seed_base")
        call_command("ensure_admin")
        self.stdout.write(
            self.style.SUCCESS(
                "Base PostgreSQL réinitialisée, migrée et initialisée."
            )
        )
