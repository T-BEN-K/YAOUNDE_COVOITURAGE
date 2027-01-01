import copy

from django.db import migrations

from config.migration_helpers import rendre_colonnes_legacy_nullables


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

    champs_a_rendre_obligatoires = []
    for nom_champ in ("origine", "destination"):
        champ = Ligne._meta.get_field(nom_champ)
        if champ.column not in colonnes:
            champ_nullable = copy.copy(champ)
            champ_nullable.null = True
            schema_editor.add_field(Ligne, champ_nullable)
            colonnes.add(champ.column)
            champs_a_rendre_obligatoires.append((champ_nullable, champ))
        else:
            with connection.cursor() as cursor:
                description = connection.introspection.get_table_description(
                    cursor,
                    table,
                )
            colonne = next(col for col in description if col.name == champ.column)
            if colonne.null_ok:
                champ_nullable = copy.copy(champ)
                champ_nullable.null = True
                champs_a_rendre_obligatoires.append((champ_nullable, champ))

    with connection.cursor() as cursor:
        cursor.execute(
            f"SELECT id, nom, {schema_editor.quote_name('origine')}, "
            f"{schema_editor.quote_name('destination')} "
            f"FROM {schema_editor.quote_name(table)}"
        )
        for ligne_id, nom, origine_actuelle, destination_actuelle in cursor.fetchall():
            origine, destination = _extraire_extremites(nom)
            mises_a_jour = []
            valeurs = []
            if not origine_actuelle:
                mises_a_jour.append(
                    f"{schema_editor.quote_name('origine')} = %s"
                )
                valeurs.append(origine)
            if not destination_actuelle:
                mises_a_jour.append(
                    f"{schema_editor.quote_name('destination')} = %s"
                )
                valeurs.append(destination)
            if mises_a_jour:
                cursor.execute(
                    f"UPDATE {schema_editor.quote_name(table)} SET "
                    f"{', '.join(mises_a_jour)} WHERE id = %s",
                    [*valeurs, ligne_id],
                )

    for champ_nullable, champ in champs_a_rendre_obligatoires:
        with connection.cursor() as cursor:
            description = connection.introspection.get_table_description(
                cursor,
                table,
            )
        colonne = next(col for col in description if col.name == champ.column)
        if colonne.null_ok:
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


def _extraire_extremites(nom):
    separateur = " ↔ "
    if separateur not in nom:
        return "À préciser", "À préciser"
    origine, destination = nom.split(separateur, 1)
    return origine.strip() or "À préciser", destination.strip() or "À préciser"


class Migration(migrations.Migration):

    atomic = False

    dependencies = [
        ("trajets", "0004_remove_ligne_description_remove_variante_duree_estimee_minutes"),
    ]

    operations = [
        migrations.RunPython(reparer_lignes_et_verification),
    ]
