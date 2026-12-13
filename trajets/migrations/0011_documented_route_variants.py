from django.db import migrations


NOMAYOS_VIA_JOUVENCE = (
    "Nomayos",
    "Mendong",
    "Montée Jouvence",
    "Rond-point Express",
    "Biyem-Assi",
    "Obili",
    "Melen",
    "Carrefour EMIA",
    "Poste centrale",
)

UNVERIFIED_LEGACY_OPTIONS = {
    "Leboudi": (
        ("Leboudi", "Nkolbisson", "Carrefour Meec", "Marché Melen", "Poste central"),
        ("Leboudi", "Carrefour Tsimi", "Carrefour Meec", "Marché Melen", "Poste central"),
    ),
    "Nomayos": (
        (
            "Nomayos", "Mendong", "Montée Jouvence", "Rond-point Express",
            "Acacias", "Biyem-Assi", "Obili", "Melen", "Carrefour EMIA",
            "Poste centrale",
        ),
        ("Nomayos", "Raccordement N3", "Mvan", "Nsam", "Mvog-Mbi", "Poste centrale"),
    ),
    "Soa": (
        ("Soa", "Emana", "Omnisports", "Essos", "Elig-Edzoa", "Poste centrale"),
        ("Soa", "Emana", "Etoudi", "Bata Nlongkak", "Warda", "Poste centrale"),
    ),
    "Mbankomo": (
        (
            "Mbankomo", "N3", "Mvan", "Carrefour Coron",
            "Mvog-Mbi", "Poste centrale",
        ),
        (
            "Mbankomo", "N3", "Mvan", "Brasseries", "Coron",
            "Mvog-Mbi", "Poste centrale",
        ),
    ),
}


def _ensure_variant(apps, database, line_name, variant_name, stops, metadata):
    Ligne = apps.get_model("trajets", "Ligne")
    Etape = apps.get_model("trajets", "Etape")
    Variante = apps.get_model("trajets", "Variante")
    VarianteEtape = apps.get_model("trajets", "VarianteEtape")

    line, _ = Ligne.objects.using(database).get_or_create(
        nom=line_name,
        defaults={"active": True},
    )
    variant, created = Variante.objects.using(database).get_or_create(
        ligne_id=line.pk,
        nom=variant_name,
        defaults=metadata,
    )
    if not created:
        return

    for order, name in enumerate(stops):
        step = Etape.objects.using(database).filter(
            ligne_id=line.pk,
            nom=name,
        ).order_by("pk").first()
        if step is None:
            step = Etape.objects.using(database).create(
                ligne_id=line.pk,
                nom=name,
                ordre=order,
                distance_depuis_precedente=None,
                distance_totale=None,
            )
        VarianteEtape.objects.using(database).create(
            variante_id=variant.pk,
            etape_id=step.pk,
            ordre=order,
        )


def seed_route_sources(apps, schema_editor):
    database = schema_editor.connection.alias
    Ligne = apps.get_model("trajets", "Ligne")
    Variante = apps.get_model("trajets", "Variante")
    Etape = apps.get_model("trajets", "Etape")
    VarianteEtape = apps.get_model("trajets", "VarianteEtape")

    existing_sources = {
        "Leboudi - Poste central": {
            "Option 1": (
                "DOCUMENT",
                "Parcours explicitement fourni dans le devoir INF221. "
                "La source confirme le parcours pédagogique, pas les horaires "
                "ni la desserte commerciale actuelle.",
                (
                    "Leboudi",
                    "Nkolbisson",
                    "Carrefour Meec",
                    "Mokolo",
                    "Poste central",
                ),
            ),
        },
        "Nomayos - Poste central": {
            "Option 1": (
                "DOCUMENT",
                "Parcours explicitement fourni dans le cahier des charges. "
                "Les arrêts et la desserte réelle restent à confirmer.",
                (
                    "Nomayos",
                    "Mendong",
                    "Carrefour Biyem-Assi",
                    "Obili",
                    "Melen",
                    "Carrefour EMIA",
                    "Poste centrale",
                ),
            ),
        },
        "Mbankomo - Poste central": {
            "Option 1": (
                "AXE_OFFICIEL",
                "Le MINTP identifie la Nationale 3 comme axe de Yaoundé. "
                "Cela confirme l'axe principal, pas chaque arrêt urbain "
                "de cette variante.",
                (
                    "Mbankomo",
                    "N3",
                    "Mvan",
                    "Nsam",
                    "Mvog-Mbi",
                    "Poste centrale",
                ),
            ),
        },
    }

    for line_name, variants in existing_sources.items():
        line = Ligne.objects.using(database).filter(nom=line_name).first()
        if line is None:
            continue
        for variant_name, (status, source, expected_stops) in variants.items():
            variant = Variante.objects.using(database).filter(
                ligne_id=line.pk,
                nom=variant_name,
            ).first()
            if (
                variant
                and variant.statut_verification == "A_VERIFIER"
                and not variant.source_reference
            ):
                recorded_stops = tuple(
                    VarianteEtape.objects.using(database)
                    .filter(variante_id=variant.pk)
                    .select_related("etape")
                    .order_by("ordre", "pk")
                    .values_list("etape__nom", flat=True)
                )
                if recorded_stops != expected_stops:
                    continue
                variant.statut_verification = status
                variant.source_reference = source
                variant.save(
                    using=database,
                    update_fields=["statut_verification", "source_reference"],
                )

    _ensure_variant(
        apps,
        database,
        "Nomayos - Poste central",
        "Via Jouvence (cahier des charges)",
        NOMAYOS_VIA_JOUVENCE,
        {
            "distance_totale": None,
            "duree_estimee_minutes": None,
            "statut_verification": "DOCUMENT",
            "source_reference": (
                "Parcours explicitement fourni dans le cahier des charges. "
                "Les arrêts et la desserte réelle restent à confirmer."
            ),
            "active": True,
        },
    )
    _ensure_variant(
        apps,
        database,
        "Poste central - Nomayos",
        "Via Jouvence (retour à confirmer)",
        tuple(reversed(NOMAYOS_VIA_JOUVENCE)),
        {
            "distance_totale": None,
            "duree_estimee_minutes": None,
            "statut_verification": "A_VERIFIER",
            "source_reference": (
                "Inversion de la variante fournie pour le sens aller; "
                "le sens des rues et les arrêts n'ont pas été vérifiés "
                "indépendamment."
            ),
            "active": True,
        },
    )

    for origin, option_groups in UNVERIFIED_LEGACY_OPTIONS.items():
        for line_name, reverse in (
            (f"{origin} - Poste central", False),
            (f"Poste central - {origin}", True),
        ):
            line = Ligne.objects.using(database).filter(nom=line_name).first()
            if line is None:
                continue
            for number, stops in enumerate(option_groups, start=2):
                expected_stops = tuple(reversed(stops)) if reverse else stops
                variant = Variante.objects.using(database).filter(
                    ligne_id=line.pk,
                    nom=f"Option {number}",
                    active=True,
                    statut_verification="A_VERIFIER",
                    source_reference="",
                ).first()
                if variant is None:
                    continue
                recorded_stops = tuple(
                    VarianteEtape.objects.using(database)
                    .filter(variante_id=variant.pk)
                    .select_related("etape")
                    .order_by("ordre", "pk")
                    .values_list("etape__nom", flat=True)
                )
                if recorded_stops == expected_stops:
                    variant.active = False
                    variant.source_reference = (
                        "Ancienne option automatique sans source confirmée; "
                        "conservée désactivée. L'administration peut la "
                        "vérifier puis la réactiver."
                    )
                    variant.save(
                        using=database,
                        update_fields=["active", "source_reference"],
                    )

    for line in Ligne.objects.using(database).all():
        for variant in Variante.objects.using(database).filter(
            ligne_id=line.pk,
            source_reference="",
        ):
            variant.source_reference = (
                "Variante issue d'une initialisation antérieure sans source "
                "cartographique documentée; étapes et desserte à confirmer."
            )
            variant.save(using=database, update_fields=["source_reference"])

class Migration(migrations.Migration):
    dependencies = [
        ("trajets", "0010_variante_duree_estimee_minutes_and_more"),
    ]

    operations = [
        migrations.RunPython(seed_route_sources, migrations.RunPython.noop),
    ]
