import copy

from django.db import migrations


def reparer_lignes_et_verification(apps, schema_editor):
    Ligne = apps.get_model("trajets", "Ligne")
    Variante = apps.get_model("trajets", "Variante")
    connection = schema_editor.connection
    table = Ligne._meta.db_table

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

    nouveaux_champs = []
    for nom_champ in ("origine", "destination"):
        champ = Ligne._meta.get_field(nom_champ)
        if champ.column in colonnes:
            continue
        champ_nullable = copy.copy(champ)
        champ_nullable.null = True
        schema_editor.add_field(Ligne, champ_nullable)
        nouveaux_champs.append((champ_nullable, champ))
        colonnes.add(champ.column)

    if nouveaux_champs:
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT id, nom FROM {schema_editor.quote_name(table)}"
            )
            for ligne_id, nom in cursor.fetchall():
                if "origine" in {field.name for _, field in nouveaux_champs}:
                    origine, _ = _extraire_extremites(nom)
                    cursor.execute(
                        f"UPDATE {schema_editor.quote_name(table)} "
                        f"SET {schema_editor.quote_name('origine')} = %s "
                        "WHERE id = %s",
                        [origine, ligne_id],
                    )
                if "destination" in {field.name for _, field in nouveaux_champs}:
                    _, destination = _extraire_extremites(nom)
                    cursor.execute(
                        f"UPDATE {schema_editor.quote_name(table)} "
                        f"SET {schema_editor.quote_name('destination')} = %s "
                        "WHERE id = %s",
                        [destination, ligne_id],
                    )
        for champ_nullable, champ in nouveaux_champs:
            schema_editor.alter_field(Ligne, champ_nullable, champ)

    variante_table = Variante._meta.db_table
    with connection.cursor() as cursor:
        tables = set(connection.introspection.table_names(cursor))
    if variante_table not in tables:
        raise RuntimeError(f"La table attendue {variante_table} est absente.")
    verification_column = Variante._meta.get_field("verification").column
    with connection.cursor() as cursor:
        cursor.execute(
            f"UPDATE {schema_editor.quote_name(variante_table)} "
            f"SET {schema_editor.quote_name(verification_column)} = %s "
            f"WHERE {schema_editor.quote_name(verification_column)} = %s",
            ["DEVOIR", "DOCUMENT"],
        )
        cursor.execute(
            f"UPDATE {schema_editor.quote_name(variante_table)} "
            f"SET {schema_editor.quote_name(verification_column)} = %s "
            f"WHERE {schema_editor.quote_name(verification_column)} IN (%s, %s)",
            ["A_VERIFIER", "AXE_OFFICIEL", "CARTOGRAPHIE"],
        )


def _extraire_extremites(nom):
    separateur = " ↔ "
    if separateur not in nom:
        return "À préciser", "À préciser"
    origine, destination = nom.split(separateur, 1)
    return origine.strip() or "À préciser", destination.strip() or "À préciser"


class Migration(migrations.Migration):

    dependencies = [
        ("trajets", "0004_remove_ligne_description_remove_variante_duree_estimee_minutes"),
    ]

    operations = [
        migrations.RunPython(reparer_lignes_et_verification),
    ]
