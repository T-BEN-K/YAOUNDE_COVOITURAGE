from django.db import migrations


PARAMETERS = (
    ("heure_debut_service", "08:00", "Début quotidien des départs autorisés."),
    ("heure_fin_service", "18:00", "Fin des déclarations et départs du jour; les courses en cours continuent."),
    ("delai_minimum_depart_minutes", "90", "Délai minimal entre une déclaration et le départ proposé."),
    ("intervalle_depart_minutes", "60", "Intervalle initial entre deux départs autorisés."),
    ("duree_tranche_minutes", "120", "Durée initiale d'une tranche de départ."),
    ("ouverture_reservations_avant_minutes", "1440", "Délai initial d'ouverture des réservations avant le départ."),
)


def seed_parameters(apps, schema_editor):
    ParametreSysteme = apps.get_model("gestion", "ParametreSysteme")
    database = schema_editor.connection.alias
    for key, value, description in PARAMETERS:
        ParametreSysteme.objects.using(database).get_or_create(
            cle=key,
            defaults={"valeur": value, "description": description},
        )


class Migration(migrations.Migration):
    dependencies = [
        ("gestion", "0002_annonce"),
        ("trajets", "0008_seed_initial_network"),
    ]

    operations = [
        migrations.RunPython(seed_parameters, migrations.RunPython.noop),
    ]
