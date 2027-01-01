import copy

from django.db import migrations


def reparer_incidents_legacy(apps, schema_editor):
    Incident = apps.get_model("reservations", "Incident")
    connection = schema_editor.connection
    table = Incident._meta.db_table

    with connection.cursor() as cursor:
        tables = set(connection.introspection.table_names(cursor))
    if table not in tables:
        raise RuntimeError(f"La table attendue {table} est absente.")

    with connection.cursor() as cursor:
        colonnes = {
            colonne.name
            for colonne in connection.introspection.get_table_description(
                cursor,
                table,
            )
        }

    description = Incident._meta.get_field("description")
    if description.column not in colonnes:
        champ_nullable = copy.copy(description)
        champ_nullable.null = True
        schema_editor.add_field(Incident, champ_nullable)

    with connection.cursor() as cursor:
        colonnes = {
            colonne.name
            for colonne in connection.introspection.get_table_description(
                cursor,
                table,
            )
        }
        sources_description = {"motif", "explication"}.issubset(colonnes)
        if sources_description:
            cursor.execute(
                f"SELECT id, motif, explication, "
                f"{schema_editor.quote_name(description.column)} "
                f"FROM {schema_editor.quote_name(table)}"
            )
            for incident_id, motif, explication, description_existante in cursor.fetchall():
                if description_existante:
                    continue
                texte = "\n\n".join(
                    partie.strip()
                    for partie in (motif or "", explication or "")
                    if partie and partie.strip()
                )
                cursor.execute(
                    f"UPDATE {schema_editor.quote_name(table)} "
                    f"SET {schema_editor.quote_name(description.column)} = %s "
                    "WHERE id = %s",
                    [texte, incident_id],
                )

    with connection.cursor() as cursor:
        description_colonne = next(
            colonne
            for colonne in connection.introspection.get_table_description(
                cursor,
                table,
            )
            if colonne.name == description.column
        )
    if description_colonne.null_ok and not sources_description:
        raise RuntimeError(
            "Les champs historiques du signalement sont absents."
        )
    if description_colonne.null_ok:
        champ_nullable = copy.copy(description)
        champ_nullable.null = True
        schema_editor.alter_field(Incident, champ_nullable, description)

    traite = Incident._meta.get_field("traite")
    traite_ajoute = traite.column not in colonnes
    if traite_ajoute:
        schema_editor.add_field(Incident, traite)

    with connection.cursor() as cursor:
        colonnes = {
            colonne.name
            for colonne in connection.introspection.get_table_description(
                cursor,
                table,
            )
        }
        if "etat" in colonnes:
            cursor.execute(
                f"SELECT id, etat FROM {schema_editor.quote_name(table)}"
            )
            for incident_id, etat in cursor.fetchall():
                cursor.execute(
                    f"UPDATE {schema_editor.quote_name(table)} "
                    f"SET {schema_editor.quote_name(traite.column)} = %s "
                    "WHERE id = %s",
                    [etat in {"RESOLU", "REJETE"}, incident_id],
                )
        elif traite_ajoute:
            raise RuntimeError("L’état historique des signalements est absent.")


class Migration(migrations.Migration):

    atomic = False

    dependencies = [
        ("reservations", "0007_remove_reservation_fin_passager"),
    ]

    operations = [
        migrations.RunPython(reparer_incidents_legacy),
    ]
