from django.db import migrations

from config.migration_helpers import assurer_schema_existant


def reparer_colonnes_trajet(apps, schema_editor):
    Trajet = apps.get_model("trajets", "Trajet")
    assurer_schema_existant(
        apps,
        schema_editor,
        "trajets",
        {"Trajet": ("sens", "prix")},
        appliquer_contraintes=False,
    )
    if schema_editor.connection.vendor == "sqlite":
        with schema_editor.connection.cursor() as cursor:
            cursor.execute(
                f"UPDATE {schema_editor.quote_name(Trajet._meta.db_table)} "
                f"SET {schema_editor.quote_name(Trajet._meta.get_field('prix').column)} "
                " = NULL WHERE "
                f"typeof({schema_editor.quote_name(Trajet._meta.get_field('prix').column)}) "
                "= 'text'",
            )


class Migration(migrations.Migration):
    dependencies = [
        ("trajets", "0006_colonnes_legacy_insertions"),
    ]

    operations = [
        migrations.RunPython(reparer_colonnes_trajet, migrations.RunPython.noop),
    ]
