from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
import os
from .models import Utilisateur, Conducteur, Passager
from .forms import ProfilForm


class UtilisateurTest(TestCase):
    def setUp(self):
        cache.clear()

    def test_ensure_admin_creates_role_and_credentials_from_environment(self):
        environment = {
            "DJANGO_ADMIN_USERNAME": "admin-integration",
            "DJANGO_ADMIN_PASSWORD": "Temporary-Admin-2026!",
            "DJANGO_ADMIN_EMAIL": "admin-integration@example.com",
        }
        previous = {key: os.environ.get(key) for key in environment}
        try:
            os.environ.update(environment)
            call_command("ensure_admin")
        finally:
            for key, value in previous.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

        admin = Utilisateur.objects.get(username="admin-integration")
        self.assertEqual(admin.role, Utilisateur.Role.ADMINISTRATEUR)
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)
        self.assertTrue(admin.check_password("Temporary-Admin-2026!"))

    @override_settings(MEDIA_UPLOADS_ENABLED=False)
    def test_profile_photo_field_is_disabled_without_persistent_media_storage(self):
        self.assertNotIn("photo", ProfilForm().fields)

    def test_connexion_retourne_a_la_page_demandee(self):
        Utilisateur.objects.create_user(username="voyageur", password="Covoiturage-2026!")
        chemin = "/reservations/42/reserver/"
        response = self.client.post(
            f"{reverse('connexion')}?next={chemin}",
            {"username": "voyageur", "password": "Covoiturage-2026!", "next": chemin},
        )
        self.assertRedirects(response, chemin, fetch_redirect_response=False)

    def test_connexion_refuse_une_redirection_externe(self):
        Utilisateur.objects.create_user(username="voyageur2", password="Covoiturage-2026!")
        response = self.client.post(
            reverse("connexion"),
            {
                "username": "voyageur2",
                "password": "Covoiturage-2026!",
                "next": "https://example.invalid/",
            },
        )
        self.assertRedirects(
            response,
            reverse("tableau_bord"),
            fetch_redirect_response=False,
        )

    def test_connexion_limite_les_tentatives_incorrectes_par_adresse(self):
        for _ in range(5):
            response = self.client.post(
                reverse("connexion"),
                {"username": "inconnu", "password": "incorrect"},
            )
            self.assertEqual(response.status_code, 200)

        response = self.client.post(
            reverse("connexion"),
            {"username": "inconnu", "password": "incorrect"},
        )
        self.assertEqual(response.status_code, 429)
        self.assertContains(response, "Trop de tentatives", status_code=429)

    def test_inscription_conducteur_cree_un_profil(self):
        response = self.client.post(reverse("inscription"), {
            "username": "conducteur1",
            "first_name": "Jean",
            "last_name": "M",
            "sexe": "M",
            "age": 24,
            "email": "j@example.com",
            "telephone": "699000000",
            "role": Utilisateur.Role.CONDUCTEUR,
            "password1": "Covoiturage-2026!",
            "password2": "Covoiturage-2026!",
        })
        self.assertEqual(response.status_code, 302)
        user = Utilisateur.objects.filter(username="conducteur1").first()
        self.assertIsNotNone(user)
        self.assertTrue(Conducteur.objects.filter(utilisateur=user).exists())
        self.assertEqual(user.sexe, "M")
        self.assertEqual(user.age, 24)

    def test_inscription_passager_cree_un_profil(self):
        response = self.client.post(reverse("inscription"), {
            "username": "passager1",
            "first_name": "Alice",
            "last_name": "N",
            "email": "a@example.com",
            "telephone": "699000001",
            "role": Utilisateur.Role.PASSAGER,
            "password1": "Covoiturage-2026!",
            "password2": "Covoiturage-2026!",
        })
        self.assertEqual(response.status_code, 302)
        user = Utilisateur.objects.filter(username="passager1").first()
        self.assertIsNotNone(user)
        self.assertTrue(Passager.objects.filter(utilisateur=user).exists())

    def test_profil_peut_modifier_sexe_et_age(self):
        user = Utilisateur.objects.create_user(
            username="passager-profil",
            password="Covoiturage-2026!",
            role=Utilisateur.Role.PASSAGER,
        )
        self.client.force_login(user)

        response = self.client.post(reverse("profil"), {
            "first_name": "Alice",
            "last_name": "N",
            "sexe": "F",
            "age": 21,
            "email": "alice@example.com",
            "telephone": "699000003",
            "adresse": "Yaounde",
        })

        self.assertRedirects(response, reverse("profil"), fetch_redirect_response=False)
        user.refresh_from_db()
        self.assertEqual(user.sexe, "F")
        self.assertEqual(user.age, 21)

    def test_conducteur_sans_profil_peut_le_creer_depuis_son_profil(self):
        user = Utilisateur.objects.create_user(
            username="ancien-conducteur",
            password="Covoiturage-2026!",
            role=Utilisateur.Role.CONDUCTEUR,
        )
        self.client.force_login(user)

        page = self.client.get(reverse("profil"))
        self.assertEqual(page.status_code, 200)
        self.assertIsNotNone(page.context["conducteur_form"])

        response = self.client.post(reverse("profil"), {
            "first_name": "Jean",
            "last_name": "M",
            "email": "jean@example.com",
            "telephone": "699000002",
            "adresse": "Yaounde",
            "numero_cni": "CNI-ANCIEN-01",
            "numero_permis": "PERMIS-ANCIEN-01",
        })
        self.assertRedirects(response, reverse("profil"), fetch_redirect_response=False)
        profil = Conducteur.objects.get(utilisateur=user)
        self.assertEqual(profil.numero_cni, "CNI-ANCIEN-01")
        self.assertEqual(profil.numero_permis, "PERMIS-ANCIEN-01")
