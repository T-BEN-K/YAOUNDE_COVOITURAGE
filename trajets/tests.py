import importlib
from datetime import datetime, timedelta
from unittest.mock import patch

from django.db import connection, models
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from utilisateurs.models import Personne
from vehicules.models import Vehicule
from .forms import DisponibiliteForm, TrajetForm
from .models import Disponibilite, Etape, Ligne, Trajet, Variante, VarianteEtape
from .services import (
    creer_trajet_depuis_disponibilite,
    etapes_du_trajet,
    premier_creneau_admissible,
)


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
                [("trajets", "0010_trajet_commence_le_trajet_termine_le")],
            ).apps
            with connection.schema_editor() as schema_editor:
                for nom_champ in ("sens", "prix"):
                    schema_editor.remove_field(
                        Trajet,
                        Trajet._meta.get_field(nom_champ),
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
            [("trajets", "0010_trajet_commence_le_trajet_termine_le")],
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
    def test_retour_utilise_sa_variante_distincte_dans_l_ordre_configure(self):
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
        variante = Variante.objects.create(
            ligne=ligne,
            nom="Variante retour",
            sens=Variante.Sens.RETOUR,
        )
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
            ["Leboudi", "Nkolbisson", "Poste central"],
        )


class DisponibiliteFormTest(TestCase):
    def setUp(self):
        self.conducteur = Personne.objects.create_user(
            username="conducteur-disponibilite",
            password="Mot-de-passe-123!",
            role=Personne.Role.CONDUCTEUR,
        )
        self.vehicule = Vehicule.objects.create(
            conducteur=self.conducteur,
            marque="Toyota",
            modele="Corolla",
            couleur="Blanche",
            immatriculation="LT-DISP",
            capacite_max=5,
            etat_general=Vehicule.EtatGeneral.BON,
            proprete_interieure=Vehicule.Proprete.CORRECT,
            etat_sieges=Vehicule.EtatSieges.CORRECT,
            niveau_confort=Vehicule.NiveauConfort.SATISFAISANT,
        )
        self.ligne = Ligne.objects.create(
            nom="Ligne disponibilité",
            origine="Origine",
            destination="Destination",
        )
        self.variante = Variante.objects.create(
            ligne=self.ligne,
            nom="Variante disponibilité",
            duree_estimee_minutes=90,
            tarif=1500,
        )

    def test_creneau_minimal_respecte_les_exemples_et_la_fermeture(self):
        with timezone.override("Africa/Douala"):
            cas = (
                (datetime(2027, 1, 1, 9, 20), datetime(2027, 1, 1, 11)),
                (datetime(2027, 1, 1, 10, 30), datetime(2027, 1, 1, 12)),
                (datetime(2027, 1, 1, 11, 15), datetime(2027, 1, 1, 13)),
                (datetime(2027, 1, 1, 18, 1), datetime(2027, 1, 2, 8)),
            )
            for valeur, resultat in cas:
                maintenant = timezone.make_aware(valeur)
                with self.subTest(maintenant=valeur):
                    self.assertEqual(
                        premier_creneau_admissible(maintenant),
                        timezone.make_aware(resultat),
                    )

    def test_formulaire_cree_un_trajet_avec_tarif_et_duree_configures(self):
        with timezone.override("Africa/Douala"):
            maintenant = timezone.make_aware(datetime(2027, 1, 1, 8))
            depart = timezone.make_aware(datetime(2027, 1, 1, 10))
            donnees = {
                "ligne": self.ligne.pk,
                "variante": self.variante.pk,
                "vehicule": self.vehicule.pk,
                "jour": "2027-01-01",
                "creneau": "10",
            }
            with patch("trajets.services.timezone.now", return_value=maintenant):
                form = DisponibiliteForm(data=donnees)
                self.assertTrue(form.is_valid(), form.errors)
                disponibilite = form.save(commit=False)
                disponibilite.conducteur = self.conducteur
                disponibilite, trajet = creer_trajet_depuis_disponibilite(
                    disponibilite,
                )

        self.assertEqual(disponibilite.depart_prevu, depart)
        self.assertIsNotNone(disponibilite.cree_le)
        self.assertEqual(trajet.prix, self.variante.tarif)
        self.assertEqual(
            trajet.echeance,
            depart + timedelta(minutes=self.variante.duree_estimee_minutes),
        )
        self.assertEqual(trajet.places_disponibles, self.vehicule.capacite_max)

    def test_disponibilite_chevauchant_un_trajet_existant_est_refusee(self):
        debut_existant = timezone.make_aware(datetime(2027, 1, 1, 10))
        Disponibilite.objects.create(
            conducteur=self.conducteur,
            ligne=self.ligne,
            variante=self.variante,
            vehicule=self.vehicule,
            depart_prevu=debut_existant,
        )
        nouvelle = Disponibilite(
            conducteur=self.conducteur,
            ligne=self.ligne,
            variante=self.variante,
            vehicule=self.vehicule,
            depart_prevu=debut_existant + timedelta(minutes=60),
        )
        with patch(
            "trajets.services.timezone.now",
            return_value=timezone.make_aware(datetime(2027, 1, 1, 8)),
        ):
            with self.assertRaisesMessage(ValueError, "chevauche"):
                creer_trajet_depuis_disponibilite(nouvelle)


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
            etat_general=Vehicule.EtatGeneral.EXCELLENT,
            proprete_interieure=Vehicule.Proprete.IMPECCABLE,
            etat_sieges=Vehicule.EtatSieges.EXCELLENT,
            niveau_confort=Vehicule.NiveauConfort.HAUT_DE_GAMME,
        )
        self.ligne = Ligne.objects.create(
            nom="Leboudi ↔ Poste central",
            origine="Leboudi",
            destination="Poste central",
        )
        self.variante = Variante.objects.create(
            ligne=self.ligne,
            nom="Variante 1",
            duree_estimee_minutes=60,
            tarif=1000,
        )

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

    def test_tarif_et_duree_doivent_etre_configures_par_l_administration(self):
        variante_non_configuree = Variante.objects.create(
            ligne=self.ligne,
            nom="Variante sans tarif",
        )
        now = timezone.now()
        form = TrajetForm(
            data={
                "ligne": self.ligne.pk,
                "variante": variante_non_configuree.pk,
                "sens": Trajet.Sens.ALLER,
                "vehicule": self.vehicule.pk,
                "depart_prevu": now + timedelta(hours=2),
                "places_disponibles": 5,
            },
        )

        self.assertFalse(form.is_valid())
        self.assertIn("variante", form.errors)
        self.assertNotIn("prix", form.fields)
        self.assertNotIn("echeance", form.fields)


class TrajetSearchTest(TestCase):
    def test_recherche_filtre_effectivement_par_date_de_depart(self):
        conducteur = Personne.objects.create_user(
            username="conducteur-recherche-date",
            password="Mot-de-passe-123!",
            role=Personne.Role.CONDUCTEUR,
        )
        vehicule = Vehicule.objects.create(
            conducteur=conducteur,
            marque="Toyota",
            modele="Corolla",
            couleur="Blanche",
            immatriculation="LT-DATE-SEARCH",
            capacite_max=4,
            etat_general=Vehicule.EtatGeneral.BON,
            proprete_interieure=Vehicule.Proprete.CORRECT,
            etat_sieges=Vehicule.EtatSieges.CORRECT,
            niveau_confort=Vehicule.NiveauConfort.SATISFAISANT,
        )
        ligne = Ligne.objects.create(
            nom="Ligne recherche date",
            origine="Origine",
            destination="Destination",
        )
        variante = Variante.objects.create(
            ligne=ligne,
            nom="Variante recherche date",
            tarif=1000,
            duree_estimee_minutes=60,
        )
        date_recherchee = timezone.localdate() + timedelta(days=2)
        trajets_attendus = []
        for decalage in (0, 1):
            depart = timezone.make_aware(
                datetime.combine(
                    date_recherchee + timedelta(days=decalage),
                    datetime.min.time(),
                )
                + timedelta(hours=9),
            )
            trajets_attendus.append(
                Trajet.objects.create(
                    conducteur=conducteur,
                    vehicule=vehicule,
                    ligne=ligne,
                    variante=variante,
                    depart_prevu=depart,
                    echeance=depart + timedelta(hours=1),
                    places_disponibles=4,
                    prix=1000,
                ),
            )

        response = self.client.get(
            reverse("rechercher_trajets"),
            {"date": date_recherchee.isoformat()},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["trajets"]), trajets_attendus[:1])

    def test_recherche_garde_le_filtre_date_et_affiche_trois_categories(self):
        date_recherchee = "2027-01-03"
        response = self.client.get(
            reverse("rechercher_trajets"),
            {"date": date_recherchee},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["selected_date"], date_recherchee)
        self.assertEqual(
            response.context["categories_vehicule"],
            Vehicule.Categorie.choices,
        )
        self.assertContains(response, 'type="date" name="date"')
        self.assertContains(response, "ECO+")
        self.assertNotContains(response, "CONFORT PLUS")

    def test_filtres_invalides_affichent_un_message_sans_faire_planter_la_page(self):
        response = self.client.get(
            reverse("rechercher_trajets"),
            {"ligne": "pas-un-identifiant", "sens": "inconnu", "date": "pas-une-date"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["erreur_recherche"])
        self.assertEqual(list(response.context["trajets"]), [])
        self.assertEqual(response.context["selected_sens"], "")

    def test_recherche_filtre_la_categorie_calculee_du_vehicule(self):
        conducteur = Personne.objects.create_user(
            username="conducteur-recherche-categorie",
            password="Mot-de-passe-123!",
            role=Personne.Role.CONDUCTEUR,
        )
        vehicule = Vehicule.objects.create(
            conducteur=conducteur,
            marque="Toyota",
            modele="Corolla",
            couleur="Blanche",
            immatriculation="LT-CAT-SEARCH",
            capacite_max=5,
            etat_general=Vehicule.EtatGeneral.EXCELLENT,
            proprete_interieure=Vehicule.Proprete.IMPECCABLE,
            etat_sieges=Vehicule.EtatSieges.EXCELLENT,
            niveau_confort=Vehicule.NiveauConfort.HAUT_DE_GAMME,
        )
        ligne = Ligne.objects.create(
            nom="Ligne recherche catégorie",
            origine="Origine",
            destination="Destination",
        )
        variante = Variante.objects.create(
            ligne=ligne,
            nom="Variante catégorie",
            tarif=1000,
            duree_estimee_minutes=60,
        )
        trajet = Trajet.objects.create(
            conducteur=conducteur,
            vehicule=vehicule,
            ligne=ligne,
            variante=variante,
            depart_prevu=timezone.now() + timedelta(hours=2),
            echeance=timezone.now() + timedelta(hours=3),
            places_disponibles=5,
            prix=1000,
        )

        response = self.client.get(
            reverse("rechercher_trajets"),
            {"categorie": Vehicule.Categorie.PRESTIGE},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["trajets"]), [trajet])
