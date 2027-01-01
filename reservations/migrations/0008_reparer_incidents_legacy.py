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
    description_ajoutee = description.column not in colonnes
    traite = Incident._meta.get_field("traite")
    traite_a_migrer = traite.column not in colonnes
    if description_ajoutee:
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
            if not {"motif", "explication"}.issubset(colonnes):
                raise RuntimeError(
                    "Les champs historiques du signalement sont absents."
                )
            cursor.execute(
                f"SELECT id, motif, explication "
                f"FROM {schema_editor.quote_name(table)}"
            )
            for incident_id, motif, explication in cursor.fetchall():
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
        schema_editor.alter_field(Incident, champ_nullable, description)

    if traite_a_migrer:
        if traite.column not in colonnes:
            schema_editor.add_field(Incident, traite)
        with connection.cursor() as cursor:
            colonnes = {
                colonne.name
                for colonne in connection.introspection.get_table_description(
                    cursor,
                    table,
                )
            }
            if "etat" not in colonnes:
                raise RuntimeError("L’état historique des signalements est absent.")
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


class Migration(migrations.Migration):

    dependencies = [
        ("reservations", "0007_remove_reservation_fin_passager"),
    ]

    operations = [
        migrations.RunPython(reparer_incidents_legacy),
    ]
