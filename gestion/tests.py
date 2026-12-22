from decimal import Decimal

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from trajets.models import Ligne, Variante, VarianteEtape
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


class PageAccessTest(TestCase):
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

    def test_pages_privees_redirigent_ver_les_connexion(self):
        urls = (
            reverse("tableau_bord"),
            reverse("conducteur_dashboard"),
            reverse("passager_dashboard"),
            reverse("admin_dashboard"),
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
