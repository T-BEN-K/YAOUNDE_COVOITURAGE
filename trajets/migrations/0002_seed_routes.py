from django.db import migrations


def seed_routes(apps, schema_editor):
    Ligne = apps.get_model("trajets", "Ligne")
    Etape = apps.get_model("trajets", "Etape")
    Variante = apps.get_model("trajets", "Variante")
    parcours = [
        ("Parcours 1", [
            ("Leboudi", 0, 0),
            ("Nkolbisson", 1, 4),
            ("Carrefour Meec", 2, 6),
            ("Mokolo", 3, 4),
            ("Poste central", 4, 2),
        ], 16),
        ("Parcours 2", [
            ("Leboudi", 0, 0),
            ("Nkolbisson", 1, 4),
            ("Carrefour Meec", 2, 6),
            ("Marché Melen", 3, 1),
            ("Poste central", 4, 4),
        ], 15),
        ("Parcours 3", [
            ("Leboudi", 0, 0),
            ("Carrefour Tsimi", 1, 5),
            ("Carrefour Meec", 2, 5),
            ("Marché Melen", 3, 1),
            ("Poste central", 4, 4),
        ], 15),
    ]
    ligne_par_circuit = {}
    for index, (nom, etapes, total) in enumerate(parcours, 1):
        ligne, _ = Ligne.objects.get_or_create(nom=nom, defaults={"description": f"Variante de référence de Yaoundé - distance totale {total} km"})
        distance_totale = 0
        etapes_objets = []
        for ordre, (nom_etape, _ordre, distance) in enumerate(etapes):
            distance_totale += distance
            etape, _ = Etape.objects.get_or_create(
                ligne=ligne,
                ordre=ordre,
                defaults={"nom": nom_etape, "distance_depuis_precedente": distance, "distance_totale": distance_totale},
            )
            etapes_objets.append(etape)
        variante, _ = Variante.objects.get_or_create(ligne=ligne, nom=f"{nom} Leboudi - Poste central", defaults={"distance_totale": total})
        variante.etapes.set(etapes_objets)


def unseed_routes(apps, schema_editor):
    Ligne = apps.get_model("trajets", "Ligne")
    Ligne.objects.filter(nom__in=["Parcours 1", "Parcours 2", "Parcours 3"]).delete()


class Migration(migrations.Migration):
    dependencies = [("trajets", "0001_initial")]
    operations = [migrations.RunPython(seed_routes, unseed_routes)]
