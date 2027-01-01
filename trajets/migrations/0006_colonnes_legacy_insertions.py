from django.db import migrations

from config.migration_helpers import rendre_colonnes_legacy_nullables


def rendre_insertions_ligne_compatibles(apps, schema_editor):
    rendre_colonnes_legacy_nullables(
        schema_editor,
        {
            "trajets_ligne": (
                "duree_embarquement_minutes",
                "duree_estimee_minutes",
            ),
            "trajets_etape": ("ordre",),
            "trajets_disponibilite": ("rang_file",),
        },
    )


class Migration(migrations.Migration):

    dependencies = [
        ("trajets", "0005_reparer_schema_legacy"),
    ]

    operations = [
        migrations.RunPython(rendre_insertions_ligne_compatibles),
    ]
