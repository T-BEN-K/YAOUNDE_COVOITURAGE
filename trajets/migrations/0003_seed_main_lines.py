from django.db import migrations


def seed_lines(apps, schema_editor):
    Ligne = apps.get_model("trajets", "Ligne")
    for nom in ["Leboudi", "Nomayos", "Soa", "Mbankomo"]:
        Ligne.objects.get_or_create(nom=nom, defaults={"description": f"Point de prise en charge: {nom}", "active": True})


def unseed_lines(apps, schema_editor):
    Ligne = apps.get_model("trajets", "Ligne")
    Ligne.objects.filter(nom__in=["Leboudi", "Nomayos", "Soa", "Mbankomo"]).delete()


class Migration(migrations.Migration):
    dependencies = [("trajets", "0002_seed_routes")]
    operations = [migrations.RunPython(seed_lines, unseed_lines)]
