from django.core.management.base import BaseCommand

from reservations.services import cloturer_trajets_echus


class Command(BaseCommand):
    help = "Clôture les trajets échus sans dépendre du paiement."

    def handle(self, *args, **options):
        count = cloturer_trajets_echus()
        self.stdout.write(self.style.SUCCESS(f"{count} trajet(s) clôturé(s)."))
