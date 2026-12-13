from django.test import TestCase
from django.urls import reverse
from utilisateurs.models import Utilisateur
from vehicules.models import Categorie, Vehicule


class PublicPagesTest(TestCase):
    def test_homepage_renders(self):
        response = self.client.get(reverse("accueil"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Connexion")
        self.assertContains(response, "name=\"username\"")
        self.assertContains(response, "name=\"password\"")
        self.assertNotContains(response, "Trouver un trajet")
        self.assertNotContains(response, "Accès administrateur")
        self.assertNotContains(response, "Créer un compte")

    def test_trip_search_renders_seeded_routes(self):
        response = self.client.get(reverse("rechercher_trajets"))
        self.assertEqual(response.status_code, 200)

    def test_authentication_and_announcements_pages_render(self):
        self.assertEqual(self.client.get(reverse("inscription")).status_code, 200)
        self.assertEqual(self.client.get(reverse("connexion")).status_code, 200)
        self.assertEqual(self.client.get(reverse("annonces")).status_code, 200)

    def test_role_dashboards_render(self):
        conducteur = Utilisateur.objects.create_user(username="driver-dashboard", password="Test-123456!", role=Utilisateur.Role.CONDUCTEUR)
        self.client.force_login(conducteur)
        self.assertEqual(self.client.get(reverse("conducteur_dashboard")).status_code, 200)
        passager = Utilisateur.objects.create_user(username="passenger-dashboard", password="Test-123456!", role=Utilisateur.Role.PASSAGER)
        self.client.force_login(passager)
        self.assertEqual(self.client.get(reverse("passager_dashboard")).status_code, 200)

    def test_frontend_administration_pages_render(self):
        admin = Utilisateur.objects.create_user(
            username="frontend-admin",
            password="Test-123456!",
            role=Utilisateur.Role.ADMINISTRATEUR,
            is_staff=True,
        )
        self.client.force_login(admin)
        paths = [
            reverse("admin_dashboard"),
            reverse("admin_utilisateurs"),
            reverse("admin_vehicules"),
            reverse("admin_incidents"),
            reverse("admin_parametres", args=["lignes"]),
        ]
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)
        conducteur = Utilisateur.objects.create_user(username="admin-edit-driver", password="Test-123456!", role=Utilisateur.Role.CONDUCTEUR)
        categorie, _ = Categorie.objects.get_or_create(nom=Categorie.Nom.ECO, defaults={"seuil_minimum": 0})
        vehicle = Vehicule.objects.create(
            conducteur=conducteur,
            marque="Toyota",
            modele="Vitz",
            couleur="Noire",
            immatriculation="ADMIN-EDIT-01",
            capacite_max=3,
            categorie=categorie,
        )
        self.assertEqual(
            self.client.get(reverse("admin_modifier_vehicule", args=[vehicle.id])).status_code,
            200,
        )
