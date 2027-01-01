from django.db import migrations

from config.migration_helpers import rendre_colonnes_legacy_nullables


def rendre_insertions_compatibles(apps, schema_editor):
    rendre_colonnes_legacy_nullables(
        schema_editor,
        {
            "reservations_reservation": (
                "confirmation_paiement_passager",
                "confirmation_paiement_conducteur",
            ),
            "paiements_paiement": ("conducteur_id", "passager_id"),
            "incidents_incident": ("motif", "explication", "etat"),
            "evaluations_avis": (
                "passager_id",
                "conducteur_id",
                "vehicule_id",
            ),
            "vehicules_evaluationvehicule": ("vehicule_id",),
        },
    )


class Migration(migrations.Migration):

    dependencies = [
        ("reservations", "0008_reparer_incidents_legacy"),
        ("trajets", "0005_reparer_schema_legacy"),
    ]

    operations = [
        migrations.RunPython(rendre_insertions_compatibles),
    ]
