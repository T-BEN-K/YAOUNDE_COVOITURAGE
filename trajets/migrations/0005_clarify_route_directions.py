from django.db import migrations


FORWARD_ROUTES = [
    (
        1,
        [
            ("Leboudi", 0),
            ("Nkolbisson", 4),
            ("Carrefour Meec", 6),
            ("Mokolo", 4),
            ("Poste central", 2),
        ],
        16,
    ),
    (
        2,
        [
            ("Leboudi", 0),
            ("Nkolbisson", 4),
            ("Carrefour Meec", 6),
            ("Marché Melen", 1),
            ("Poste central", 4),
        ],
        15,
    ),
    (
        3,
        [
            ("Leboudi", 0),
            ("Carrefour Tsimi", 5),
            ("Carrefour Meec", 5),
            ("Marché Melen", 1),
            ("Poste central", 4),
        ],
        15,
    ),
]

RETURN_ROUTES = [
    (
        1,
        [
            ("Poste central", 0),
            ("Mokolo", 2),
            ("Carrefour Meec", 4),
            ("Nkolbisson", 6),
            ("Leboudi", 4),
        ],
        16,
    ),
    (
        2,
        [
            ("Poste central", 0),
            ("Marché Melen", 4),
            ("Carrefour Meec", 1),
            ("Nkolbisson", 6),
            ("Leboudi", 4),
        ],
        15,
    ),
    (
        3,
        [
            ("Poste central", 0),
            ("Marché Melen", 4),
            ("Carrefour Meec", 1),
            ("Carrefour Tsimi", 5),
            ("Leboudi", 5),
        ],
        15,
    ),
]


def _ensure_route(apps, line_name, description, option, stops, total):
    Ligne = apps.get_model("trajets", "Ligne")
    Etape = apps.get_model("trajets", "Etape")
    Variante = apps.get_model("trajets", "Variante")

    line, _ = Ligne.objects.get_or_create(
        nom=line_name,
        defaults={"description": description, "active": True},
    )
    line.description = description
    line.active = True
    line.save(update_fields=["description", "active"])

    variant, _ = Variante.objects.get_or_create(
        ligne=line,
        nom=f"Option {option}",
        defaults={"distance_totale": total, "active": True},
    )
    variant.distance_totale = total
    variant.active = True
    variant.save(update_fields=["distance_totale", "active"])

    cumulative_distance = 0
    steps = []
    for order, (name, distance) in enumerate(stops):
        cumulative_distance += distance
        step, _ = Etape.objects.get_or_create(
            ligne=line,
            ordre=order,
            defaults={
                "nom": name,
                "distance_depuis_precedente": distance,
                "distance_totale": cumulative_distance,
            },
        )
        step.nom = name
        step.distance_depuis_precedente = distance
        step.distance_totale = cumulative_distance
        step.save(update_fields=["nom", "distance_depuis_precedente", "distance_totale"])
        steps.append(step)
    variant.etapes.set(steps)


def clarify_route_directions(apps, _schema_editor):
    Ligne = apps.get_model("trajets", "Ligne")
    Variante = apps.get_model("trajets", "Variante")

    for option, stops, total in FORWARD_ROUTES:
        legacy_name = f"Parcours {option}"
        new_name = f"Leboudi - Poste central - Option {option}"
        legacy_line = Ligne.objects.filter(nom=legacy_name).first()
        line = Ligne.objects.filter(nom=new_name).first()
        if line is None and legacy_line is not None:
            line = legacy_line
            line.nom = new_name
            line.save(update_fields=["nom"])
            legacy_variant = Variante.objects.filter(ligne=line).first()
            if legacy_variant is not None:
                legacy_variant.nom = f"Option {option}"
                legacy_variant.save(update_fields=["nom"])
        _ensure_route(
            apps,
            new_name,
            f"Départ de Leboudi vers le Poste central, option {option}.",
            option,
            stops,
            total,
        )

    for option, stops, total in RETURN_ROUTES:
        _ensure_route(
            apps,
            f"Poste central - Leboudi - Option {option}",
            f"Départ du Poste central vers Leboudi, option {option}.",
            option,
            stops,
            total,
        )


class Migration(migrations.Migration):
    dependencies = [("trajets", "0004_disponibilite_uniq_disponibilite_conducteur_depart")]

    operations = [
        migrations.RunPython(clarify_route_directions, migrations.RunPython.noop),
    ]
