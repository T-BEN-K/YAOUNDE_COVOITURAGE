from django.db import migrations


def figer_les_prix(apps, schema_editor):
    Trajet = apps.get_model("trajets", "Trajet")
    for trajet in Trajet.objects.select_related("ligne", "vehicule").iterator():
        tarif = (
            trajet.ligne.tarifs.filter(
                categorie_id=trajet.vehicule.categorie_id,
                actif=True,
            ).first()
        )
        if tarif is not None:
            trajet.prix = tarif.prix
            trajet.save(update_fields=["prix"])


class Migration(migrations.Migration):
    dependencies = [
        ("trajets", "0013_trajet_prix"),
        ("vehicules", "0004_alter_categorie_nom"),
    ]

    operations = [
        migrations.RunPython(figer_les_prix, migrations.RunPython.noop),
    ]
