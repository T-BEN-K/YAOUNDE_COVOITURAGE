from datetime import time

from django.db import migrations


OUTBOUND_ROUTES = {
    "Nomayos": (
        (
            "Nomayos", "Mendong", "Carrefour Biyem-Assi", "Obili", "Melen",
            "Carrefour EMIA", "Poste centrale",
        ),
        (
            "Nomayos", "Mendong", "Montée Jouvence", "Rond-point Express",
            "Acacias", "Biyem-Assi", "Obili", "Melen", "Carrefour EMIA",
            "Poste centrale",
        ),
        ("Nomayos", "Raccordement N3", "Mvan", "Nsam", "Mvog-Mbi", "Poste centrale"),
    ),
    "Soa": (
        ("Soa", "Emana", "Carrefour Etoudi", "Nlongkak", "Warda", "Poste centrale"),
        ("Soa", "Emana", "Omnisports", "Essos", "Elig-Edzoa", "Poste centrale"),
        ("Soa", "Emana", "Etoudi", "Bata Nlongkak", "Warda", "Poste centrale"),
    ),
    "Mbankomo": (
        ("Mbankomo", "N3", "Mvan", "Nsam", "Mvog-Mbi", "Poste centrale"),
        ("Mbankomo", "N3", "Mvan", "Carrefour Coron", "Mvog-Mbi", "Poste centrale"),
        ("Mbankomo", "N3", "Mvan", "Brasseries", "Coron", "Mvog-Mbi", "Poste centrale"),
    ),
}

BASE_LINES = (
    "Leboudi - Poste central",
    "Poste central - Leboudi",
    "Nomayos - Poste central",
    "Poste central - Nomayos",
    "Soa - Poste central",
    "Poste central - Soa",
    "Mbankomo - Poste central",
    "Poste central - Mbankomo",
)


def _ensure_line(apps, database, name, description):
    Ligne = apps.get_model("trajets", "Ligne")
    line, _ = Ligne.objects.using(database).get_or_create(
        nom=name,
        defaults={"description": description, "active": True},
    )
    return line


def _ensure_variant(apps, database, line, number, stops):
    Etape = apps.get_model("trajets", "Etape")
    Variante = apps.get_model("trajets", "Variante")
    variant, _ = Variante.objects.using(database).get_or_create(
        ligne_id=line.pk,
        nom=f"Option {number}",
        defaults={"distance_totale": None, "active": True},
    )
    if variant.etapes.using(database).exists():
        return

    ordered_steps = []
    for order, name in enumerate(stops):
        step = (
            Etape.objects.using(database)
            .filter(ligne_id=line.pk, nom=name, ordre=order)
            .order_by("pk")
            .first()
        )
        if step is None:
            step = Etape.objects.using(database).create(
                ligne_id=line.pk,
                nom=name,
                ordre=order,
                distance_depuis_precedente=None,
                distance_totale=None,
            )
        ordered_steps.append(step)
    variant.etapes.set(ordered_steps)


def _ensure_default_hours(apps, database, line):
    RegleHoraire = apps.get_model("trajets", "RegleHoraire")
    for day in range(7):
        for start_hour in range(8, 18, 2):
            start = time(start_hour, 0)
            finish = time(min(start_hour + 2, 18), 0)
            RegleHoraire.objects.using(database).get_or_create(
                ligne_id=line.pk,
                jour_semaine=day,
                heure_premier_depart=start,
                defaults={
                    "heure_ouverture": start,
                    "heure_fermeture": finish,
                    "intervalle_minutes": 60,
                    "duree_estimee_minutes": None,
                    "ouverture_reservations_avant_minutes": 1440,
                    "active": True,
                },
            )


def seed_initial_network(apps, schema_editor):
    database = schema_editor.connection.alias
    Ligne = apps.get_model("trajets", "Ligne")

    for origin in OUTBOUND_ROUTES:
        forward_name = f"{origin} - Poste central"
        return_name = f"Poste central - {origin}"
        forward = _ensure_line(
            apps,
            database,
            forward_name,
            f"Ligne directionnelle de {origin} vers le Poste central.",
        )
        returning = _ensure_line(
            apps,
            database,
            return_name,
            f"Proposition de retour du Poste central vers {origin}; étapes à vérifier par l'administration.",
        )
        for number, stops in enumerate(OUTBOUND_ROUTES[origin], start=1):
            _ensure_variant(apps, database, forward, number, stops)
            _ensure_variant(apps, database, returning, number, tuple(reversed(stops)))

    for name in BASE_LINES:
        line = Ligne.objects.using(database).filter(nom=name).first()
        if line is None:
            continue
        _ensure_default_hours(apps, database, line)

    for old_name in ("Leboudi", "Nomayos", "Soa", "Mbankomo"):
        legacy = Ligne.objects.using(database).filter(nom=old_name).first()
        if legacy is not None and not legacy.variantes.exists():
            legacy.active = False
            legacy.save(using=database, update_fields=["active"])


class Migration(migrations.Migration):
    dependencies = [
        ("trajets", "0007_alter_disponibilite_options_and_more"),
    ]

    operations = [
        migrations.RunPython(seed_initial_network, migrations.RunPython.noop),
    ]
