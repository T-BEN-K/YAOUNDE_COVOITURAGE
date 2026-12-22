from decimal import Decimal

from django.core.management.base import BaseCommand

from trajets.models import Etape, Ligne, Variante, VarianteEtape


ROUTES = {
    "Leboudi ↔ Poste central": {
        "origine": "Leboudi",
        "destination": "Poste central",
        "verification": Variante.Verification.DEVOIR,
        "source_reference": "TP INF221 — tableau des trajets de Leboudi",
        "variantes": [
            (
                "Variante 1",
                ["Leboudi", "Nkolbisson", "Carrefour Meec", "Mokolo", "Poste central"],
                [None, Decimal("4"), Decimal("6"), Decimal("4"), Decimal("2")],
                Decimal("16"),
            ),
            (
                "Variante 2",
                ["Leboudi", "Nkolbisson", "Carrefour Meec", "Marché Melen", "Poste central"],
                [None, Decimal("4"), Decimal("6"), Decimal("1"), Decimal("4")],
                Decimal("15"),
            ),
            (
                "Variante 3",
                ["Leboudi", "Carrefour Tsimi", "Carrefour Meec", "Marché Melen", "Poste central"],
                [None, Decimal("5"), Decimal("5"), Decimal("1"), Decimal("4")],
                Decimal("15"),
            ),
        ],
    },
    "Nomayos ↔ Poste central": {
        "origine": "Nomayos",
        "destination": "Poste central",
        "variantes": [
            ("Variante 1", ["Nomayos", "Mendong", "Carrefour Biyem-Assi", "Obili", "Melen", "Carrefour EMIA", "Poste central"]),
            ("Variante 2", ["Nomayos", "Mendong", "Montée Jouvence", "Rond-point Express", "Acacias", "Biyem-Assi", "Obili", "Melen", "Carrefour EMIA", "Poste central"]),
            ("Variante 3", ["Nomayos", "N3", "Mvan", "Nsam", "Mvog-Mbi", "Poste central"]),
        ],
    },
    "Soa ↔ Poste central": {
        "origine": "Soa",
        "destination": "Poste central",
        "variantes": [
            ("Variante 1", ["Soa", "Emana", "Carrefour Etoudi", "Nlongkak", "Warda", "Poste central"]),
            ("Variante 2", ["Soa", "Emana", "Omnisports", "Essos", "Elig-Edzoa", "Poste central"]),
            ("Variante 3", ["Soa", "Etoudi", "Bata Nlongkak", "Warda", "Poste central"]),
        ],
    },
    "Mbankomo ↔ Poste central": {
        "origine": "Mbankomo",
        "destination": "Poste central",
        "variantes": [
            ("Variante 1", ["Mbankomo", "N3", "Mvan", "Nsam", "Poste central"]),
            ("Variante 2", ["Mbankomo", "Coron", "Mvan", "Nsam", "Poste central"]),
            ("Variante 3", ["Mbankomo", "Brasseries", "Coron", "Mvog-Mbi", "Poste central"]),
        ],
    },
}


class Command(BaseCommand):
    help = "Initialise les catégories, les quatre lignes et les douze variantes."

    def handle(self, *args, **options):
        for nom_ligne, data in ROUTES.items():
            ligne, _ = Ligne.objects.update_or_create(
                nom=nom_ligne,
                defaults={
                    "origine": data["origine"],
                    "destination": data["destination"],
                    "active": True,
                },
            )
            for variante_data in data["variantes"]:
                nom_variante = variante_data[0]
                noms_etapes = variante_data[1]
                distances = variante_data[2] if len(variante_data) > 2 else None
                distance_totale = variante_data[3] if len(variante_data) > 3 else None
                variante, _ = Variante.objects.update_or_create(
                    ligne=ligne,
                    nom=nom_variante,
                    defaults={
                        "active": True,
                        "distance_totale": distance_totale,
                        "verification": data.get(
                            "verification",
                            Variante.Verification.A_VERIFIER,
                        ),
                        "source_reference": data.get(
                            "source_reference",
                            "Cahier des charges — parcours à vérifier sur le terrain.",
                        ),
                    },
                )
                for ordre, nom_etape in enumerate(noms_etapes, start=1):
                    etape, _ = Etape.objects.get_or_create(
                        ligne=ligne,
                        nom=nom_etape,
                    )
                    VarianteEtape.objects.update_or_create(
                        variante=variante,
                        etape=etape,
                        defaults={
                            "ordre": ordre,
                            "distance_depuis_precedente": (
                                distances[ordre - 1] if distances else None
                            ),
                        },
                    )

        self.stdout.write(
            self.style.SUCCESS(
                "Base initialisée: 4 lignes et 12 variantes."
            )
        )
