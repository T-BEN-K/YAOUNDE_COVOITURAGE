from django.core.management.base import BaseCommand
from reservations.services import cloturer_demandes_expirees, cloturer_echeances


class Command(BaseCommand):
    help = "Annule les réservations non embarquées et clôture les trajets à leur échéance."

    def handle(self, *args, **options):
        requests = cloturer_demandes_expirees()
        count = cloturer_echeances()
        self.stdout.write(
            self.style.SUCCESS(
                f"{requests} demande(s) expirée(s), {count} trajet(s) traité(s)"
            )
        )
