from django.db import models


def assurer_schema_existant(
    apps,
    schema_editor,
    app_label,
    champs_par_modele,
    modeles_contraintes=(),
    modeles_a_creer=(),
    appliquer_contraintes=True,
):
    connection = schema_editor.connection
    noms_tables = set(connection.introspection.table_names())
    noms_modeles = set(champs_par_modele) | set(modeles_contraintes)

    for nom_modele in modeles_a_creer:
        modele = apps.get_model(app_label, nom_modele)
        if modele._meta.db_table not in noms_tables:
            schema_editor.create_model(modele)
            noms_tables.add(modele._meta.db_table)
        noms_modeles.add(nom_modele)

    for nom_modele, noms_champs in champs_par_modele.items():
        modele = apps.get_model(app_label, nom_modele)
        table = modele._meta.db_table
        if table not in noms_tables:
            raise RuntimeError(f"La table attendue {table} est absente.")
        for nom_champ in noms_champs:
            colonnes = _colonnes_table(connection, table)
            champ = modele._meta.get_field(nom_champ)
            if champ.many_to_many or champ.column in colonnes:
                continue
            try:
                schema_editor.add_field(modele, champ)
            except Exception as exc:
                raise RuntimeError(
                    f"Impossible d’ajouter {table}.{champ.column}."
                ) from exc

    if not appliquer_contraintes:
        return

    for nom_modele in noms_modeles:
        modele = apps.get_model(app_label, nom_modele)
        table = modele._meta.db_table
        contraintes = _contraintes_table(connection, table)

        for contrainte in modele._meta.constraints:
            if contrainte.name in contraintes:
                continue
            noms_champs = getattr(contrainte, "fields", ())
            if isinstance(contrainte, models.UniqueConstraint) and noms_champs:
                colonnes = [
                    modele._meta.get_field(nom).column
                    for nom in noms_champs
                ]
                if _a_unicite_sur_colonnes(contraintes, colonnes):
                    continue
            schema_editor.add_constraint(modele, contrainte)
            contraintes = _contraintes_table(connection, table)

        for noms_champs in modele._meta.unique_together:
            colonnes = [
                modele._meta.get_field(nom).column
                for nom in noms_champs
            ]
            if _a_unicite_sur_colonnes(contraintes, colonnes):
                continue
            nom = schema_editor._create_index_name(
                table,
                colonnes,
                suffix="_uniq",
            )
            schema_editor.add_constraint(
                modele,
                models.UniqueConstraint(fields=noms_champs, name=nom),
            )
            contraintes = _contraintes_table(connection, table)


def _colonnes_table(connection, table):
    with connection.cursor() as cursor:
        return {
            colonne.name
            for colonne in connection.introspection.get_table_description(
                cursor,
                table,
            )
        }


def _contraintes_table(connection, table):
    with connection.cursor() as cursor:
        return connection.introspection.get_constraints(cursor, table)


def _a_unicite_sur_colonnes(contraintes, colonnes):
    attendues = set(colonnes)
    return any(
        contrainte.get("unique")
        and set(contrainte.get("columns") or ()) == attendues
        for contrainte in contraintes.values()
    )


def rendre_colonnes_legacy_nullables(schema_editor, colonnes_par_table):
    connection = schema_editor.connection
    with connection.cursor() as cursor:
        tables = set(connection.introspection.table_names(cursor))
        for table, noms_colonnes in colonnes_par_table.items():
            if table not in tables:
                continue
            description = connection.introspection.get_table_description(
                cursor,
                table,
            )
            colonnes = {colonne.name: colonne for colonne in description}
            for nom_colonne in noms_colonnes:
                colonne = colonnes.get(nom_colonne)
                if colonne is None or colonne.null_ok:
                    continue
                if connection.vendor != "postgresql":
                    raise RuntimeError(
                        f"Impossible de rendre {table}.{nom_colonne} nullable "
                        f"sur le moteur {connection.vendor}."
                    )
                cursor.execute(
                    f"ALTER TABLE {schema_editor.quote_name(table)} "
                    f"ALTER COLUMN {schema_editor.quote_name(nom_colonne)} "
                    "DROP NOT NULL"
                )
