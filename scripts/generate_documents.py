import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.apps import apps
from django.db import models
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    LongTable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

DOCS = ROOT / "docs"
DOCS.mkdir(exist_ok=True)

APP_LABELS = ("utilisateurs", "vehicules", "trajets", "reservations", "gestion")
APP_DESCRIPTIONS = {
    "utilisateurs": "Comptes, authentification, identité et profils Conducteur/Passager.",
    "vehicules": "Voitures, catégories, critères, validation et évaluations de véhicules.",
    "trajets": "Lignes, variantes, étapes, horaires, tarifs, disponibilités et trajets.",
    "reservations": "Demandes FIFO, réservations, paiements, incidents, avis et cycle de vie.",
    "gestion": "Tableaux de bord, annonces, paramètres et administration métier.",
}
SERVICE_MODULES = (
    ("utilisateurs/services/profiles.py", "Synchronisation des profils liés au rôle utilisateur."),
    ("vehicules/services/categories.py", "Calcul fixe des catégories sur quatre niveaux."),
    ("vehicules/services/verification.py", "Transitions de vérification des véhicules."),
    ("trajets/services/availability.py", "Validation des créneaux, horaires et départs autorisés."),
    ("trajets/services/publication.py", "Publication d'un trajet et création de disponibilité."),
    ("reservations/services/booking.py", "Attribution, contrôle de capacité, disponibilité et ordre d'arrivée."),
    ("reservations/services/queue.py", "File par ligne/date, préférence horaire facultative, attribution FIFO et réattribution."),
    ("reservations/services/lifecycle.py", "Prise en charge, fin de réservation et clôture des échéances."),
    ("reservations/services/payments.py", "Confirmation bilatérale et enregistrement des paiements."),
    ("reservations/services/incidents.py", "Signalement et traitement des incidents."),
    ("reservations/services/evaluations.py", "Avis, évaluations de véhicule et notes moyennes."),
)

styles = getSampleStyleSheet()
title_style = ParagraphStyle(
    "ProjectTitle",
    parent=styles["Title"],
    alignment=TA_CENTER,
    textColor=colors.HexColor("#087c61"),
    fontSize=20,
    leading=24,
    spaceAfter=8,
)
subtitle_style = ParagraphStyle(
    "ProjectSubtitle",
    parent=styles["Normal"],
    alignment=TA_CENTER,
    textColor=colors.HexColor("#53645e"),
    fontSize=9,
    leading=12,
    spaceAfter=14,
)
section_style = ParagraphStyle(
    "ProjectSection",
    parent=styles["Heading2"],
    textColor=colors.HexColor("#087c61"),
    fontSize=12,
    leading=15,
    spaceBefore=10,
    spaceAfter=6,
)
small_style = ParagraphStyle(
    "TableText",
    parent=styles["BodyText"],
    fontSize=7.5,
    leading=9,
)
small_bold_style = ParagraphStyle(
    "TableHeading",
    parent=small_style,
    fontName="Helvetica-Bold",
    textColor=colors.white,
)
normal_style = ParagraphStyle(
    "ProjectBody",
    parent=styles["BodyText"],
    fontSize=9,
    leading=13,
    spaceAfter=5,
)
TABLE_STYLE = TableStyle(
    [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#087c61")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cfdbd5")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f7f4")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
)


def _p(text, style=small_style):
    return Paragraph(str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"), style)


def _field_type(field):
    field_type = field.get_internal_type()
    if isinstance(field, models.DecimalField):
        field_type += f"({field.max_digits},{field.decimal_places})"
    elif getattr(field, "max_length", None):
        field_type += f"({field.max_length})"
    elif isinstance(field, models.CharField):
        field_type += "(?)"
    if isinstance(field, (models.ForeignKey, models.OneToOneField)):
        related = field.remote_field.model._meta.label
        relation = "1-1" if isinstance(field, models.OneToOneField) else "N-1"
        field_type = f"{relation} vers {related}"
    return field_type


def _field_constraints(field):
    values = []
    if field.primary_key:
        values.append("PK")
    if field.unique and not field.primary_key:
        values.append("UNIQUE")
    if field.null:
        values.append("NULL")
    if isinstance(field, (models.ForeignKey, models.OneToOneField)):
        values.append(f"colonne {field.column}")
    return ", ".join(values) or "—"


def _model_constraints(model):
    constraints = []
    for constraint in model._meta.constraints:
        constraints.append(constraint.name or constraint.__class__.__name__)
    for unique_fields in model._meta.unique_together:
        constraints.append("UNIQUE(" + ", ".join(unique_fields) + ")")
    return constraints


def _domain_models():
    return [
        model
        for model in apps.get_models()
        if model._meta.app_label in APP_LABELS
        and not model._meta.abstract
        and not model._meta.proxy
    ]


def schema_pdf():
    path = DOCS / "SCHEMA_RELATIONNEL_YAOUNDE_COVOITURAGE.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=landscape(A4),
        rightMargin=13 * mm,
        leftMargin=13 * mm,
        topMargin=13 * mm,
        bottomMargin=13 * mm,
        title="Schéma relationnel de Yaoundé Covoiturage",
    )
    story = [
        Paragraph("SCHÉMA RELATIONNEL — YAOUNDÉ COVOITURAGE", title_style),
        Paragraph(
            "Référence générée directement depuis les modèles Django des cinq domaines métier. "
            "Les noms de tables et relations sont ceux déclarés dans le code. "
            "Personne est abstraite : ses attributs sont hérités par Utilisateur sans table distincte.",
            subtitle_style,
        ),
    ]
    for model in _domain_models():
        story.append(Paragraph(
            f"{model._meta.label} — table <b>{model._meta.db_table}</b>",
            section_style,
        ))
        rows = [[_p("Champ", small_bold_style), _p("Type / relation", small_bold_style), _p("Contraintes", small_bold_style)]]
        for field in model._meta.local_fields:
            rows.append([
                _p(field.name),
                _p(_field_type(field)),
                _p(_field_constraints(field)),
            ])
        for field in model._meta.local_many_to_many:
            rows.append([
                _p(field.name),
                _p(f"N-N via {field.remote_field.through._meta.db_table}"),
                _p("—"),
            ])
        table = LongTable(rows, colWidths=[150, 270, 340], repeatRows=1, hAlign="LEFT")
        table.setStyle(TABLE_STYLE)
        story.append(table)
        constraints = _model_constraints(model)
        if constraints:
            story.append(Spacer(1, 3))
            story.append(_p("Contraintes : " + "; ".join(constraints), small_style))
        story.append(Spacer(1, 7))

    story.append(PageBreak())
    story.append(Paragraph("RELATIONS ENTRE LES ENTITÉS", title_style))
    story.append(Paragraph(
        "N-1 indique plusieurs enregistrements rattachés à une entité; 1-1 indique une relation unique; "
        "N-N désigne une association matérialisée par une table intermédiaire.",
        subtitle_style,
    ))
    relation_rows = [[_p("Modèle source", small_bold_style), _p("Relation", small_bold_style), _p("Modèle cible", small_bold_style)]]
    for model in _domain_models():
        for field in model._meta.local_fields:
            if isinstance(field, (models.ForeignKey, models.OneToOneField)):
                kind = "1-1" if isinstance(field, models.OneToOneField) else "N-1"
                relation_rows.append([
                    _p(model._meta.label),
                    _p(f"{field.name} · {kind}"),
                    _p(field.remote_field.model._meta.label),
                ])
        for field in model._meta.local_many_to_many:
            relation_rows.append([
                _p(model._meta.label),
                _p(f"{field.name} · N-N · {field.remote_field.through._meta.db_table}"),
                _p(field.remote_field.model._meta.label),
            ])
    relations = LongTable(relation_rows, colWidths=[245, 300, 215], repeatRows=1, hAlign="LEFT")
    relations.setStyle(TABLE_STYLE)
    story.append(relations)
    doc.build(story)


def architecture_pdf():
    path = DOCS / "ARCHITECTURE_TECHNIQUE.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="Architecture technique de Yaoundé Covoiturage",
    )
    story = [
        Paragraph("ARCHITECTURE TECHNIQUE", title_style),
        Paragraph("YAOUNDÉ COVOITURAGE · Django · architecture par domaines", subtitle_style),
        Paragraph("Organisation générale", section_style),
        Paragraph(
            "Le projet sépare les entités persistantes (modèles), les formulaires d'entrée, "
            "les vues de coordination et les règles métier réutilisables dans les services. "
            "Les cinq applications métier regroupent les classes qui évoluent ensemble.",
            normal_style,
        ),
    ]
    app_rows = [[_p("Application", small_bold_style), _p("Responsabilité", small_bold_style)]]
    for label, description in APP_DESCRIPTIONS.items():
        app_rows.append([_p(label), _p(description)])
    app_table = Table(app_rows, colWidths=[125, 365], repeatRows=1)
    app_table.setStyle(TABLE_STYLE)
    story.append(app_table)

    story.append(Paragraph("Classes UML repérables dans le code", section_style))
    uml_rows = [
        [_p("Classe métier", small_bold_style), _p("Modèle Django / table", small_bold_style), _p("Conception", small_bold_style)],
        [_p("Personne"), _p("utilisateurs.Personne (abstraite)"), _p("Base de l'identité, hérite d'AbstractUser.")],
        [_p("Conducteur"), _p("utilisateurs.Conducteur"), _p("Profil 1-1 lié à Utilisateur; compte conservé lors d'un changement de rôle.")],
        [_p("Passager"), _p("utilisateurs.Passager"), _p("Profil 1-1 lié à Utilisateur.")],
        [_p("Voiture"), _p("vehicules.Vehicule · vehicules_vehicule"), _p("Alias Python Voiture; le nom et la table historiques restent stables.")],
        [_p("Trajet"), _p("trajets.Trajet · trajets_trajet"), _p("Relie conducteur, véhicule, ligne et variante.")],
        [_p("Réservation"), _p("reservations.Reservation · reservations_reservation"), _p("Relie le passager au trajet; ordre d'arrivée et confirmations.")],
        [_p("DemandeTrajet"), _p("reservations.DemandeTrajet · reservations_demandetrajet"), _p("File FIFO par passager, ligne, date et tranche; convertie en réservation à l'attribution.")],
        [_p("Paiement"), _p("reservations.Paiement · paiements_paiement"), _p("Enregistré lorsque passager et conducteur ont confirmé le paiement en personne.")],
    ]
    uml_table = Table(uml_rows, colWidths=[90, 170, 230], repeatRows=1)
    uml_table.setStyle(TABLE_STYLE)
    story.append(uml_table)

    story.append(Paragraph("Services métier", section_style))
    service_rows = [[_p("Module", small_bold_style), _p("Responsabilité", small_bold_style)]]
    service_rows.extend([[_p(module), _p(description)] for module, description in SERVICE_MODULES])
    services_table = LongTable(service_rows, colWidths=[205, 285], repeatRows=1)
    services_table.setStyle(TABLE_STYLE)
    story.append(services_table)

    story.append(Paragraph("Parcours métier simplifié", section_style))
    for item in (
        "1. Le conducteur enregistre un véhicule; les services calculent la catégorie et contrôlent sa validation.",
        "2. Il publie un trajet sur une ligne, une variante et un créneau autorisé.",
        "3. Le passager réserve un trajet publié ou demande une place pour une ligne/date, avec préférence horaire facultative.",
        "4. Sans préférence, les véhicules sont examinés par départ croissant puis ordre de déclaration; les demandes restent FIFO.",
        "5. Conducteur et passager confirment séparément la prise en charge et le paiement en personne.",
        "6. Le passager termine le trajet; la commande périodique clôture les échéances et expire les demandes dépassées.",
    ):
        story.append(Paragraph(item, normal_style))

    story.append(Paragraph("Arborescence pédagogique", section_style))
    tree = (
        "config/                 paramètres et URLs du projet<br/>"
        "utilisateurs/           Personne, Utilisateur, Conducteur, Passager<br/>"
        "vehicules/              Voiture, catégories, vérification, évaluations<br/>"
        "trajets/                lignes, étapes, variantes, horaires, tarifs, trajets<br/>"
        "reservations/           réservations, paiements, incidents, avis et services<br/>"
        "gestion/                tableaux de bord, annonces, administration métier<br/>"
        "templates/              pages HTML regroupées par domaine<br/>"
        "static/                 feuilles de style et ressources front-end<br/>"
        "scripts/                génération des documents du projet<br/>"
        "paiements/, incidents/, evaluations/, annonces/  adaptateurs d'URL historiques"
    )
    story.append(Paragraph(tree, normal_style))

    story.append(Paragraph("Base de données et déploiement", section_style))
    story.append(Paragraph(
        "SQLite est le défaut local; DATABASE_URL sélectionne PostgreSQL en production, avec le même ORM. "
        "Les migrations additives conservent les tables et les comptes de la base SQLite courante. "
        "Les corridors Leboudi, Nomayos, Soa et Mbankomo ont trois variantes directionnelles chacun. "
        "Les distances inconnues restent non renseignées et les itinéraires retour des trois nouveaux axes "
        "doivent être vérifiés. La configuration Render/Neon est préparée mais la connexion PostgreSQL, "
        "le transfert des données et le déploiement distant ne sont pas exécutés. "
        "Les photos sont désactivées en production jusqu'à la configuration d'un stockage externe persistant.",
        normal_style,
    ))
    doc.build(story)


def cahier_pdf():
    path = DOCS / "CAHIER_DES_CHARGES_YAOUNDE_COVOITURAGE.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="Cahier des charges — Yaoundé Covoiturage",
    )
    sections = [
        ("Présentation du projet", "Yaoundé Covoiturage est une plateforme web mettant en relation conducteurs et passagers pour des trajets partagés à Yaoundé."),
        ("Objectif général", "Faciliter la publication, la réservation et le suivi de trajets partagés, avec contrôles métier et administration."),
        ("Acteurs", "Le conducteur gère son véhicule, publie un trajet et suit les réservations. Le passager recherche, réserve, confirme, paie et évalue. L'administrateur contrôle les données, configure les règles et traite les incidents."),
        ("Fonctionnalités", "Authentification et profils; catégories de véhicules; corridors et horaires administrables; demande passager en file FIFO; attribution automatique et contrôle de capacité; réattribution après annulation; confirmations de prise en charge; double confirmation d'un paiement en personne; incidents; évaluations; tableaux de bord."),
        ("Itinéraires de référence", "Les corridors Leboudi, Nomayos, Soa et Mbankomo relient leur commune au Poste central dans les deux sens et proposent trois variantes par sens. Les distances inconnues ne sont pas inventées; les retours des trois nouveaux axes restent à valider."),
        ("Valeurs par défaut et mise en service", "Les migrations installent des durées indicatives (120 minutes pour Leboudi, 90 minutes ailleurs et 15 minutes d'embarquement) ainsi que les tarifs de base : 1 000 FCFA ECO, 1 500 FCFA CONFORT, 2 000 FCFA CONFORT PLUS et 2 500 FCFA PRESTIGE. Les tarifs peuvent être ajustés; les seuils de classement restent fixes. Les distances inconnues restent non renseignées."),
        ("Contraintes techniques", "Application Django avec utilisateur personnalisé, ORM relationnel, SQLite en local et PostgreSQL par DATABASE_URL en production, interface HTML/CSS responsive, services métier et migrations. Le déploiement Render/Neon est préparé mais doit être connecté manuellement."),
        ("Résultat attendu", "Une application modulaire, maintenable, documentée et vérifiée par des tests automatisés, adaptée à une présentation universitaire de niveau L2."),
    ]
    story = [Paragraph("CAHIER DES CHARGES — YAOUNDÉ COVOITURAGE", title_style), Spacer(1, 8)]
    for name, text in sections:
        story.append(Paragraph(name, section_style))
        story.append(Paragraph(text, normal_style))
    doc.build(story)


if __name__ == "__main__":
    schema_pdf()
    architecture_pdf()
    cahier_pdf()
