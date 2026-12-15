from django.db import migrations
from decimal import Decimal


def normaliser_categories(apps, schema_editor):
    Categorie = apps.get_model("vehicules", "Categorie")
    CritereCategorie = apps.get_model("vehicules", "CritereCategorie")
    Vehicule = apps.get_model("vehicules", "Vehicule")
    Tarif = apps.get_model("trajets", "Tarif")

    definitions = (
        ("ECO", 4, "Catégorie économique."),
        ("CONFORT", 7, "Catégorie confort."),
        ("CONFORT PLUS", 11, "Catégorie confort plus."),
        ("PRESTIGE", 14, "Catégorie prestige."),
    )
    categories = {}
    for nom, seuil, description in definitions:
        categorie, _ = Categorie.objects.get_or_create(
            nom=nom,
            defaults={"seuil_minimum": seuil, "description": description, "active": True},
        )
        categorie.seuil_minimum = seuil
        categorie.description = description
        categorie.active = True
        categorie.save(update_fields=["seuil_minimum", "description", "active"])
        categories[nom] = categorie

    old_ecoplus = Categorie.objects.filter(nom="ECO+").first()
    if old_ecoplus:
        for vehicule in Vehicule.objects.filter(categorie=old_ecoplus):
            vehicule.categorie = categories["CONFORT"]
            vehicule.save(update_fields=["categorie"])

        for tarif in Tarif.objects.filter(categorie=old_ecoplus):
            existing = Tarif.objects.filter(
                ligne_id=tarif.ligne_id,
                categorie=categories["CONFORT"],
            ).exclude(pk=tarif.pk).first()
            if existing:
                tarif.delete()
            else:
                tarif.categorie = categories["CONFORT"]
                tarif.save(update_fields=["categorie"])

        CritereCategorie.objects.filter(categorie=old_ecoplus).delete()
        old_ecoplus.delete()

    CritereCategorie.objects.all().delete()

    Ligne = apps.get_model("trajets", "Ligne")
    tarifs_indicatifs = {
        "ECO": Decimal("1000.00"),
        "CONFORT": Decimal("1500.00"),
        "CONFORT PLUS": Decimal("2000.00"),
        "PRESTIGE": Decimal("2500.00"),
    }
    for ligne in Ligne.objects.all():
        for nom, prix in tarifs_indicatifs.items():
            Tarif.objects.get_or_create(
                ligne_id=ligne.pk,
                categorie=categories[nom],
                defaults={"prix": prix, "actif": True},
            )
        Tarif.objects.filter(
            ligne_id=ligne.pk,
            categorie=categories["PRESTIGE"],
            prix=Decimal("2000.00"),
        ).update(prix=Decimal("2500.00"))

    for vehicule in Vehicule.objects.all():
        valeurs = (
            vehicule.espace_interieur,
            vehicule.etat_general,
            vehicule.proprete,
            vehicule.confort,
        )

        def niveau(valeur):
            if valeur >= 75:
                return 4
            if valeur >= 50:
                return 3
            if valeur >= 25:
                return 2
            return 1

        score = sum(niveau(valeur) for valeur in valeurs)
        if score >= 14:
            nom = "PRESTIGE"
        elif score >= 11:
            nom = "CONFORT PLUS"
        elif score >= 7:
            nom = "CONFORT"
        else:
            nom = "ECO"
        vehicule.categorie = categories[nom]
        vehicule.save(update_fields=["categorie"])


class Migration(migrations.Migration):
    dependencies = [
        ("vehicules", "0004_alter_categorie_nom"),
        ("trajets", "0013_trajet_prix"),
    ]

    operations = [
        migrations.RunPython(normaliser_categories, migrations.RunPython.noop),
    ]
