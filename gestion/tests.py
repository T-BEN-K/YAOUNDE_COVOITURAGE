from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.core.management import call_command
from django.db import OperationalError
from django.test import TestCase
from django.urls import reverse

from reservations.models import Incident
from trajets.models import Ligne, Trajet, Variante, VarianteEtape
from utilisateurs.models import Personne


class SeedBaseTest(TestCase):
    def test_seed_base_cree_quatre_lignes_et_douze_variantes(self):
        call_command("seed_base")

        self.assertEqual(Ligne.objects.count(), 4)
        self.assertEqual(Variante.objects.count(), 12)

    def test_leboudi_conserve_les_distances_du_cahier(self):
        call_command("seed_base")

        ligne = Ligne.objects.get(nom="Leboudi ↔ Poste central")
        variantes = {
            variante.nom: variante
            for variante in Variante.objects.filter(ligne=ligne)
        }
        self.assertEqual(variantes["Variante 1"].distance_totale, Decimal("16"))
        self.assertEqual(variantes["Variante 2"].distance_totale, Decimal("15"))
        self.assertEqual(variantes["Variante 3"].distance_totale, Decimal("15"))
        self.assertEqual(
            variantes["Variante 1"].verification,
            Variante.Verification.DEVOIR,
        )

        distances = list(
            VarianteEtape.objects.filter(variante=variantes["Variante 1"])
            .order_by("ordre")
            .values_list("distance_depuis_precedente", flat=True)
        )
        self.assertEqual(
            distances,
            [None, Decimal("4"), Decimal("6"), Decimal("4"), Decimal("2")],
        )

    def test_seed_ne_remplace_pas_une_configuration_admin(self):
        call_command("seed_base")
        ligne = Ligne.objects.get(nom="Leboudi ↔ Poste central")
        variante = Variante.objects.get(ligne=ligne, nom="Variante 1")
        ligne.active = False
        ligne.save(update_fields=["active"])
        variante.distance_totale = Decimal("99")
        variante.save(update_fields=["distance_totale"])

        call_command("seed_base")

        ligne.refresh_from_db()
        variante.refresh_from_db()
        self.assertFalse(ligne.active)
        self.assertEqual(variante.distance_totale, Decimal("99"))


class PageAccessTest(TestCase):
    def test_accueil_ne_propose_que_connexion_ou_inscription(self):
        response = self.client.get(reverse("accueil"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("connexion"))
        self.assertContains(response, reverse("inscription"))
        self.assertNotContains(response, "rechercher_trajets")
        self.assertNotContains(response, "Rechercher un trajet")
        self.assertNotContains(response, "site-nav")

    def test_pages_publiques_sont_accessibles(self):
        for url_name in (
            "accueil",
            "connexion",
            "inscription",
            "rechercher_trajets",
            "health_check",
        ):
            with self.subTest(url_name=url_name):
                response = self.client.get(reverse(url_name))
                self.assertEqual(response.status_code, 200)

    def test_controle_sante_signale_une_base_indisponible(self):
        with self.assertLogs("config.health", level="ERROR"):
            with patch(
                "config.health.connection.cursor",
                side_effect=OperationalError("database unavailable"),
            ):
                response = self.client.get(reverse("health_check"))

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"status": "unavailable"})

    def test_controle_sante_signale_un_schema_trajet_incomplet(self):
        with self.assertLogs("config.health", level="ERROR"):
            with patch(
                "config.health.connection.introspection.get_table_description",
                return_value=[
                    SimpleNamespace(name=champ.column)
                    for champ in Trajet._meta.local_concrete_fields
                    if champ.name != "sens"
                ],
            ):
                response = self.client.get(reverse("health_check"))

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"status": "unavailable"})

    def test_pages_privees_redirigent_ver_les_connexion(self):
        urls = (
            reverse("tableau_bord"),
            reverse("conducteur_dashboard"),
            reverse("passager_dashboard"),
            reverse("admin_dashboard"),
            reverse("admin_incidents"),
            reverse("admin_utilisateurs"),
            reverse("admin_parametres", args=["lignes"]),
            reverse("profil"),
            reverse("mes_vehicules"),
            reverse("ajouter_vehicule"),
            reverse("modifier_vehicule", args=[999]),
            reverse("publier_trajet"),
            reverse("declarer_disponibilite"),
            reverse("reserver", args=[999]),
            reverse("confirmer_prise", args=[999]),
            reverse("confirmer_paiement", args=[999]),
            reverse("signaler_incident", args=[999]),
            reverse("evaluer", args=[999]),
        )

        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response.url.startswith(reverse("connexion")))

    def test_les_roles_sont_rediriges_vers_leur_espace(self):
        passager = Personne.objects.create_user(
            username="passager-page",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        self.client.force_login(passager)

        response = self.client.get(reverse("conducteur_dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("tableau_bord"))

        conducteur = Personne.objects.create_user(
            username="conducteur-page",
            password="Mot-de-passe-123!",
            role=Personne.Role.CONDUCTEUR,
        )
        self.client.force_login(conducteur)
        response = self.client.get(reverse("passager_dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("tableau_bord"))

    def test_les_espaces_de_role_sont_rendus(self):
        passager = Personne.objects.create_user(
            username="passager-rendu",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        self.client.force_login(passager)
        self.assertEqual(self.client.get(reverse("passager_dashboard")).status_code, 200)

        conducteur = Personne.objects.create_user(
            username="conducteur-rendu",
            password="Mot-de-passe-123!",
            role=Personne.Role.CONDUCTEUR,
        )
        self.client.force_login(conducteur)
        self.assertEqual(self.client.get(reverse("conducteur_dashboard")).status_code, 200)

        admin = Personne.objects.create_user(
            username="admin-rendu",
            password="Mot-de-passe-123!",
            role=Personne.Role.ADMINISTRATEUR,
            is_staff=True,
        )
        self.client.force_login(admin)
        self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, 200)


class AdminUtilisateursPaginationTest(TestCase):
    def setUp(self):
        self.admin = Personne.objects.create_user(
            username="admin-pagination",
            password="Mot-de-passe-123!",
            role=Personne.Role.ADMINISTRATEUR,
            is_staff=True,
        )
        self.client.force_login(self.admin)

    def test_liste_utilisateurs_est_pagee_et_accepte_une_page_invalide(self):
        for index in range(21):
            Personne.objects.create_user(
                username=f"compte-{index:02}",
                password="Mot-de-passe-123!",
                role=Personne.Role.PASSAGER,
            )

        premiere_page = self.client.get(reverse("admin_utilisateurs"))
        self.assertEqual(premiere_page.status_code, 200)
        self.assertEqual(
            premiere_page.context["utilisateurs"].paginator.num_pages,
            2,
        )

        seconde_page = self.client.get(
            reverse("admin_utilisateurs"),
            {"page": "2"},
        )
        self.assertContains(seconde_page, "compte-20")
        self.assertNotContains(seconde_page, "compte-00")

        page_invalide = self.client.get(
            reverse("admin_utilisateurs"),
            {"page": "pas-un-numero"},
        )
        self.assertEqual(page_invalide.status_code, 200)
        self.assertEqual(page_invalide.context["utilisateurs"].number, 1)


class AdminDashboardTest(TestCase):
    def setUp(self):
        self.admin = Personne.objects.create_user(
            username="admin-dashboard",
            password="Mot-de-passe-123!",
            role=Personne.Role.ADMINISTRATEUR,
            is_staff=True,
        )
        self.client.force_login(self.admin)

    def test_les_espaces_ne_cloturent_pas_les_trajets_sur_une_requete_get(self):
        passager = Personne.objects.create_user(
            username="passager-sans-cloture",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        conducteur = Personne.objects.create_user(
            username="conducteur-sans-cloture",
            password="Mot-de-passe-123!",
            role=Personne.Role.CONDUCTEUR,
        )
        for utilisateur, espace in (
            (self.admin, "admin_dashboard"),
            (passager, "passager_dashboard"),
            (conducteur, "conducteur_dashboard"),
        ):
            with self.subTest(espace=espace):
                self.client.force_login(utilisateur)
                with patch(
                    "reservations.services.cloturer_trajets_echus",
                ) as cloturer:
                    response = self.client.get(reverse(espace))
                self.assertEqual(response.status_code, 200)
                cloturer.assert_not_called()

    def test_dashboard_expose_les_actions_essentielles_sans_statistiques(self):
        response = self.client.get(reverse("admin_dashboard"))

        self.assertEqual(response.status_code, 200)
        for key in (
            "utilisateurs",
            "trajets",
            "reservations",
            "paiements",
            "incidents",
        ):
            self.assertNotIn(key, response.context)
        self.assertContains(response, reverse("admin_utilisateurs"))
        self.assertContains(response, reverse("admin_incidents"))
        self.assertContains(response, reverse("admin_parametres", args=["lignes"]))
        self.assertContains(response, reverse("admin_parametres", args=["vehicules"]))

    def test_connexion_admin_ouvre_directement_son_espace(self):
        self.client.logout()

        response = self.client.post(
            reverse("connexion"),
            {
                "username": self.admin.username,
                "password": "Mot-de-passe-123!",
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.redirect_chain,
            [(reverse("admin_dashboard"), 302)],
        )
        self.assertContains(response, "Gestion de la plateforme")

    def test_admin_peut_traiter_un_incident_et_il_disparait_de_la_file(self):
        auteur = Personne.objects.create_user(
            username="auteur-incident",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        incident = Incident.objects.create(
            auteur=auteur,
            type=Incident.Type.RETARD,
            description="Le trajet a subi un retard.",
        )

        liste = self.client.get(reverse("admin_incidents"))
        self.assertContains(liste, "Le trajet a subi un retard.")
        self.assertFalse(Incident.objects.get(pk=incident.pk).traite)

        response = self.client.post(
            reverse("admin_marquer_incident_traite", args=[incident.pk]),
        )

        self.assertRedirects(response, reverse("admin_incidents"))
        incident.refresh_from_db()
        self.assertTrue(incident.traite)
        self.assertEqual(incident.traite_par, self.admin)
        self.assertIsNotNone(incident.traite_le)
        self.assertNotContains(
            self.client.get(reverse("admin_incidents")),
            "Le trajet a subi un retard.",
        )

    def test_traitement_incident_refuse_get_et_inconnu(self):
        auteur = Personne.objects.create_user(
            username="auteur-incident-http",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        incident = Incident.objects.create(
            auteur=auteur,
            type=Incident.Type.AUTRE,
            description="Signalement de test.",
        )

        url = reverse("admin_marquer_incident_traite", args=[incident.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(
            self.client.post(
                reverse("admin_marquer_incident_traite", args=[99999]),
            ).status_code,
            404,
        )
        incident.refresh_from_db()
        self.assertFalse(incident.traite)

    def test_un_passager_ne_peut_pas_traiter_un_incident(self):
        passager = Personne.objects.create_user(
            username="passager-incidents",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        incident = Incident.objects.create(
            auteur=passager,
            type=Incident.Type.AUTRE,
            description="Signalement à conserver.",
        )
        self.client.force_login(passager)

        response = self.client.post(
            reverse("admin_marquer_incident_traite", args=[incident.pk]),
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("tableau_bord"))
        incident.refresh_from_db()
        self.assertFalse(incident.traite)

    def test_suppression_directe_d_une_ligne_est_refusee(self):
        ligne = Ligne.objects.create(
            nom="Ligne protégée",
            origine="Test",
            destination="Centre",
        )

        self.client.post(
            reverse("admin_parametres", args=["lignes"]),
            {"item_id": ligne.pk, "action": "delete"},
        )

        self.assertTrue(Ligne.objects.filter(pk=ligne.pk).exists())
