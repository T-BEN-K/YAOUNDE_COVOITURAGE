import importlib
from datetime import timedelta

from django.db import connection, models
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from utilisateurs.models import Personne
from vehicules.models import Vehicule
from .forms import TrajetForm
from .models import Etape, Ligne, Trajet, Variante, VarianteEtape
from .services import etapes_du_trajet


class ConsolidationEtapesLegacyTest(TransactionTestCase):
    def test_fusionne_les_doublons_sans_perdre_les_etapes_de_variantes(self):
        ligne = Ligne.objects.create(
            nom="Ligne migration legacy",
            origine="Origine",
            destination="Destination",
        )
        variante_1 = Variante.objects.create(ligne=ligne, nom="Variante 1")
        variante_2 = Variante.objects.create(ligne=ligne, nom="Variante 2")
        etape_principale = Etape.objects.create(ligne=ligne, nom="Poste centrale")

        specifications = (
            (Etape, ("ligne", "nom"), {"ligne_id", "nom"}),
            (Variante, ("ligne", "nom"), {"ligne_id", "nom"}),
        )
        contraintes_a_restaurer = []
        for modele, champs, colonnes_attendues in specifications:
            with connection.cursor() as cursor:
                contraintes = connection.introspection.get_constraints(
                    cursor,
                    modele._meta.db_table,
                )
            nom_contrainte = next(
                nom
                for nom, contrainte in contraintes.items()
                if contrainte.get("unique")
                and set(contrainte.get("columns") or ()) == colonnes_attendues
            )
            unicite = models.UniqueConstraint(fields=champs, name=nom_contrainte)
            contraintes_a_restaurer.append(
                (modele, champs, colonnes_attendues, nom_contrainte, unicite),
            )
            if connection.vendor == "sqlite":
                with connection.cursor() as cursor:
                    cursor.execute(
                        f"DROP INDEX {connection.ops.quote_name(nom_contrainte)}"
                    )
            else:
                with connection.schema_editor() as schema_editor:
                    schema_editor.remove_constraint(modele, unicite)

        try:
            variante_doublon = Variante.objects.create(
                ligne=ligne,
                nom="Variante 1",
            )
            etape_doublon = Etape.objects.create(
                ligne=ligne,
                nom="Poste centrale",
            )
            VarianteEtape.objects.create(
                variante=variante_1,
                etape=etape_principale,
                ordre=1,
            )
            VarianteEtape.objects.create(
                variante=variante_1,
                etape=etape_doublon,
                ordre=2,
            )
            VarianteEtape.objects.create(
                variante=variante_2,
                etape=etape_doublon,
                ordre=1,
            )
            VarianteEtape.objects.create(
                variante=variante_doublon,
                etape=etape_doublon,
                ordre=1,
            )

            migration = importlib.import_module("trajets.migrations.0002_initial")
            migration_apps = MigrationExecutor(connection).loader.project_state(
                [("trajets", "0002_initial")],
            ).apps
            TrajetHistorique = migration_apps.get_model("trajets", "Trajet")
            with connection.schema_editor() as schema_editor:
                for nom_champ in ("sens", "prix"):
                    schema_editor.remove_field(
                        TrajetHistorique,
                        TrajetHistorique._meta.get_field(nom_champ),
                    )
            with connection.schema_editor() as schema_editor:
                migration.reparer_schema_legacy(migration_apps, schema_editor)

            etape_doublon.refresh_from_db()
            variante_doublon.refresh_from_db()
            self.assertNotEqual(etape_doublon.nom, etape_principale.nom)
            self.assertNotEqual(variante_doublon.nom, variante_1.nom)
            self.assertEqual(
                VarianteEtape.objects.get(variante=variante_2).etape_id,
                etape_principale.pk,
            )
            self.assertEqual(
                VarianteEtape.objects.filter(variante=variante_1).count(),
                2,
            )
            with connection.cursor() as cursor:
                colonnes_trajet = {
                    colonne.name
                    for colonne in connection.introspection.get_table_description(
                        cursor,
                        Trajet._meta.db_table,
                    )
                }
            self.assertTrue({"sens", "prix"}.issubset(colonnes_trajet))
        finally:
            VarianteEtape.objects.filter(variante__ligne=ligne).delete()
            Etape.objects.filter(ligne=ligne).delete()
            Variante.objects.filter(ligne=ligne).delete()
            ligne.delete()
            for modele, champs, colonnes_attendues, nom_contrainte, unicite in contraintes_a_restaurer:
                with connection.cursor() as cursor:
                    contraintes = connection.introspection.get_constraints(
                        cursor,
                        modele._meta.db_table,
                    )
                if not any(
                    contrainte.get("unique")
                    and set(contrainte.get("columns") or ()) == colonnes_attendues
                    for contrainte in contraintes.values()
                ):
                    if connection.vendor == "sqlite":
                        colonnes_sql = ", ".join(
                            connection.ops.quote_name(f"{champ}_id")
                            if champ != "nom"
                            else connection.ops.quote_name(champ)
                            for champ in champs
                        )
                        with connection.cursor() as cursor:
                            cursor.execute(
                                f"CREATE UNIQUE INDEX "
                                f"{connection.ops.quote_name(nom_contrainte)} "
                                f"ON {connection.ops.quote_name(modele._meta.db_table)} "
                                f"({colonnes_sql})"
                            )
                    else:
                        with connection.schema_editor() as schema_editor:
                            schema_editor.add_constraint(modele, unicite)


class ReparerColonnesTrajetManquantesTest(TransactionTestCase):
    def test_migration_recree_sens_et_prix_sans_perdre_les_trajets(self):
        conducteur = Personne.objects.create_user(
            username="conducteur-reparation-schema",
            password="Mot-de-passe-123!",
            role=Personne.Role.CONDUCTEUR,
        )
        vehicule = Vehicule.objects.create(
            conducteur=conducteur,
            marque="Toyota",
            modele="Corolla",
            couleur="Blanche",
            immatriculation="LT-REPARATION",
            capacite_max=4,
        )
        ligne = Ligne.objects.create(
            nom="Ligne réparation schéma",
            origine="Origine",
            destination="Destination",
        )
        variante = Variante.objects.create(ligne=ligne, nom="Variante 1")
        trajet = Trajet.objects.create(
            conducteur=conducteur,
            vehicule=vehicule,
            ligne=ligne,
            variante=variante,
            sens=Trajet.Sens.RETOUR,
            depart_prevu=timezone.now() + timedelta(hours=2),
            echeance=timezone.now() + timedelta(hours=4),
            places_disponibles=3,
            prix=1500,
        )
        migration = importlib.import_module(
            "trajets.migrations.0007_reparer_colonnes_trajet_manquantes",
        )
        migration_apps = MigrationExecutor(connection).loader.project_state(
            [("trajets", "0007_reparer_colonnes_trajet_manquantes")],
        ).apps

        try:
            with connection.schema_editor() as schema_editor:
                for nom_champ in ("sens", "prix"):
                    schema_editor.remove_field(
                        Trajet,
                        Trajet._meta.get_field(nom_champ),
                    )

            with connection.schema_editor() as schema_editor:
                migration.reparer_colonnes_trajet(
                    migration_apps,
                    schema_editor,
                )

            trajet.refresh_from_db()
            self.assertEqual(trajet.sens, Trajet.Sens.ALLER)
            self.assertIsNone(trajet.prix)
            self.assertEqual(trajet.conducteur, conducteur)
        finally:
            with connection.cursor() as cursor:
                colonnes = {
                    colonne.name
                    for colonne in connection.introspection.get_table_description(
                        cursor,
                        Trajet._meta.db_table,
                    )
                }
            with connection.schema_editor() as schema_editor:
                for nom_champ in ("sens", "prix"):
                    champ = Trajet._meta.get_field(nom_champ)
                    if champ.column not in colonnes:
                        schema_editor.add_field(Trajet, champ)


class SensTrajetTest(TestCase):
    def test_retour_inverse_lordre_des_etapes(self):
        conducteur = Personne.objects.create_user(
            username="conducteur",
            password="Mot-de-passe-123!",
            role=Personne.Role.CONDUCTEUR,
        )
        vehicule = Vehicule.objects.create(
            conducteur=conducteur,
            marque="Toyota",
            modele="Corolla",
            couleur="Blanche",
            immatriculation="LT-002",
            capacite_max=5,
        )
        ligne = Ligne.objects.create(
            nom="Leboudi ↔ Poste central",
            origine="Leboudi",
            destination="Poste central",
        )
        variante = Variante.objects.create(ligne=ligne, nom="Variante 1")
        for ordre, nom in enumerate(("Leboudi", "Nkolbisson", "Poste central"), start=1):
            etape = Etape.objects.create(ligne=ligne, nom=nom)
            VarianteEtape.objects.create(
                variante=variante,
                etape=etape,
                ordre=ordre,
            )
        now = timezone.now()
        trajet = Trajet.objects.create(
            conducteur=conducteur,
            vehicule=vehicule,
            ligne=ligne,
            variante=variante,
            sens=Trajet.Sens.RETOUR,
            depart_prevu=now + timedelta(hours=2),
            echeance=now + timedelta(hours=4),
            places_disponibles=5,
        )

        self.assertEqual(
            etapes_du_trajet(trajet),
            ["Poste central", "Nkolbisson", "Leboudi"],
        )


class TrajetFormTest(TestCase):
    def setUp(self):
        self.conducteur = Personne.objects.create_user(
            username="conducteur-form",
            password="Mot-de-passe-123!",
            role=Personne.Role.CONDUCTEUR,
        )
        self.vehicule = Vehicule.objects.create(
            conducteur=self.conducteur,
            marque="Toyota",
            modele="Corolla",
            couleur="Blanche",
            immatriculation="LT-FORM",
            capacite_max=5,
        )
        self.ligne = Ligne.objects.create(
            nom="Leboudi ↔ Poste central",
            origine="Leboudi",
            destination="Poste central",
        )
        self.variante = Variante.objects.create(ligne=self.ligne, nom="Variante 1")

    def test_variante_doit_appartenir_a_la_ligne(self):
        autre_ligne = Ligne.objects.create(
            nom="Nomayos ↔ Poste central",
            origine="Nomayos",
            destination="Poste central",
        )
        autre_variante = Variante.objects.create(ligne=autre_ligne, nom="Variante 1")
        now = timezone.now()
        form = TrajetForm(
            data={
                "ligne": self.ligne.pk,
                "variante": autre_variante.pk,
                "sens": Trajet.Sens.ALLER,
                "vehicule": self.vehicule.pk,
                "depart_prevu": now + timedelta(hours=2),
                "echeance": now + timedelta(hours=4),
                "places_disponibles": 5,
                "prix": "1000",
            },
        )
        self.assertFalse(form.is_valid())
        self.assertIn("__all__", form.errors)

    def test_places_ne_peuvent_pas_depasser_capacite(self):
        now = timezone.now()
        form = TrajetForm(
            data={
                "ligne": self.ligne.pk,
                "variante": self.variante.pk,
                "sens": Trajet.Sens.ALLER,
                "vehicule": self.vehicule.pk,
                "depart_prevu": now + timedelta(hours=2),
                "echeance": now + timedelta(hours=4),
                "places_disponibles": 6,
                "prix": "1000",
            },
        )
        self.assertFalse(form.is_valid())
        self.assertIn("__all__", form.errors)


class TrajetSearchTest(TestCase):
    def test_filtres_invalides_affichent_un_message_sans_faire_planter_la_page(self):
        response = self.client.get(
            reverse("rechercher_trajets"),
            {"ligne": "pas-un-identifiant", "sens": "inconnu", "date": "pas-une-date"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["erreur_recherche"])
        self.assertEqual(list(response.context["trajets"]), [])
        self.assertEqual(response.context["selected_sens"], "")
