from django.db import migrations


def seed_categories(apps, schema_editor):
    Categorie = apps.get_model("vehicules", "Categorie")
    CritereCategorie = apps.get_model("vehicules", "CritereCategorie")
    definitions = [
        ("ECO", 0, "Véhicule économique"),
        ("ECO+", 60, "Véhicule économique confort"),
        ("PRESTIGE", 80, "Véhicule haut de gamme"),
    ]
    for nom, seuil, description in definitions:
        categorie, _ = Categorie.objects.get_or_create(nom=nom, defaults={"seuil_minimum": seuil, "description": description})
        for critere in ("Espace intérieur", "État général", "Propreté", "Confort"):
            CritereCategorie.objects.get_or_create(categorie=categorie, nom=critere, defaults={"poids": 1, "seuil": seuil})


def unseed_categories(apps, schema_editor):
    Categorie = apps.get_model("vehicules", "Categorie")
    Categorie.objects.filter(nom__in=["ECO", "ECO+", "PRESTIGE"]).delete()


class Migration(migrations.Migration):
    dependencies = [("vehicules", "0001_initial")]
    operations = [migrations.RunPython(seed_categories, unseed_categories)]
