from django.core.cache import cache
from django.contrib.auth import authenticate
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from io import StringIO
import os
from .models import Utilisateur, Conducteur, Passager
from .forms import ProfilForm


class UtilisateurTest(TestCase):
    def setUp(self):
        cache.clear()

    def test_environment_admin_backend_provisions_and_authenticates_account(self):
        previous = {
            key: os.environ.get(key)
            for key in ("DJANGO_ADMIN_USERNAME", "DJANGO_ADMIN_PASSWORD")
        }
        try:
            os.environ["DJANGO_ADMIN_USERNAME"] = "environment-admin"
            os.environ["DJANGO_ADMIN_PASSWORD"] = "Bl4z31158*"
            admin = authenticate(
                username="environment-admin",
                password="Bl4z31158*",
            )
        finally:
            for key, value in previous.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

        self.assertIsNotNone(admin)
        self.assertEqual(admin.role, Utilisateur.Role.ADMINISTRATEUR)
        self.assertTrue(admin.is_active)
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)
        self.assertTrue(admin.check_password("Bl4z31158*"))

    def test_environment_admin_backend_does_not_authenticate_other_users(self):
        user = Utilisateur.objects.create_user(
            username="ordinary-user",
            password="Covoiturage-2026!",
            role=Utilisateur.Role.PASSAGER,
        )
        previous = {
            key: os.environ.get(key)
            for key in ("DJANGO_ADMIN_USERNAME", "DJANGO_ADMIN_PASSWORD")
        }
        try:
            os.environ["DJANGO_ADMIN_USERNAME"] = "environment-admin"
            os.environ["DJANGO_ADMIN_PASSWORD"] = "Bl4z31158*"
            result = authenticate(
                username=user.username,
                password="Bl4z31158*",
            )
        finally:
            for key, value in previous.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

        self.assertIsNone(result)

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

    def test_ensure_admin_preserves_matching_password_hash(self):
        admin = Utilisateur.objects.create_superuser(
            username="admin-no-reset",
            email="old@example.com",
            password="Temporary-Admin-2026!",
        )
        original_password_hash = admin.password
        environment = {
            "DJANGO_ADMIN_USERNAME": admin.username,
            "DJANGO_ADMIN_PASSWORD": "Temporary-Admin-2026!",
            "DJANGO_ADMIN_EMAIL": "new@example.com",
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
        admin.refresh_from_db()
        self.assertEqual(admin.password, original_password_hash)
        self.assertTrue(admin.check_password("Temporary-Admin-2026!"))
        self.assertEqual(admin.role, Utilisateur.Role.ADMINISTRATEUR)

    def test_ensure_admin_promotes_existing_user_without_resetting_matching_password(self):
        password = "Short-Admin1!"
        admin = Utilisateur.objects.create_user(
            username="existing-admin-account",
            password=password,
            role=Utilisateur.Role.PASSAGER,
        )
        original_password_hash = admin.password
        environment = {
            "DJANGO_ADMIN_USERNAME": admin.username,
            "DJANGO_ADMIN_PASSWORD": password,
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

        admin.refresh_from_db()
        self.assertEqual(admin.password, original_password_hash)
        self.assertTrue(admin.check_password(password))
        self.assertEqual(admin.role, Utilisateur.Role.ADMINISTRATEUR)
        self.assertTrue(admin.is_active)
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)

    def test_ensure_admin_verify_only_does_not_modify_or_disclose_password(self):
        password = "Temporary-Admin-2026!"
        admin = Utilisateur.objects.create_superuser(
            username="admin-verify-only",
            email="verify@example.com",
            password=password,
        )
        admin.role = Utilisateur.Role.ADMINISTRATEUR
        admin.save(update_fields=["role"])
        original_password_hash = admin.password
        environment = {
            "DJANGO_ADMIN_USERNAME": admin.username,
            "DJANGO_ADMIN_PASSWORD": password,
            "DJANGO_ADMIN_EMAIL": "verify@example.com",
        }
        previous = {key: os.environ.get(key) for key in environment}
        output = StringIO()
        try:
            os.environ.update(environment)
            call_command("ensure_admin", verify_only=True, stdout=output)
        finally:
            for key, value in previous.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

        admin.refresh_from_db()
        self.assertEqual(admin.password, original_password_hash)
        self.assertIn("status=ok", output.getvalue())
        self.assertNotIn(password, output.getvalue())

    def test_real_authentication_redirects_administrator_to_custom_dashboard(self):
        admin = Utilisateur.objects.create_user(
            username="admin-real-login",
            password="Covoiturage-2026!",
            role=Utilisateur.Role.ADMINISTRATEUR,
            is_staff=True,
            is_superuser=True,
        )
        response = self.client.post(
            reverse("connexion"),
            {"username": admin.username, "password": "Covoiturage-2026!"},
            follow=True,
        )
        self.assertRedirects(
            response,
            reverse("admin_dashboard"),
            fetch_redirect_response=True,
        )

    def test_real_authentication_can_enter_django_admin_with_admin_account(self):
        admin = Utilisateur.objects.create_superuser(
            username="django-admin-real-login",
            email="django-admin-real@example.com",
            password="Covoiturage-2026!",
            role=Utilisateur.Role.ADMINISTRATEUR,
        )
        response = self.client.post(
            reverse("connexion"),
            {
                "username": admin.username,
                "password": "Covoiturage-2026!",
                "next": "/admin/",
            },
        )
        self.assertRedirects(
            response,
            "/admin/",
            fetch_redirect_response=False,
        )

    def test_real_authentication_redirects_conductor_to_conductor_dashboard(self):
        conducteur = Utilisateur.objects.create_user(
            username="conducteur-real-login",
            password="Covoiturage-2026!",
            role=Utilisateur.Role.CONDUCTEUR,
        )
        response = self.client.post(
            reverse("connexion"),
            {"username": conducteur.username, "password": "Covoiturage-2026!"},
            follow=True,
        )
        self.assertRedirects(
            response,
            reverse("conducteur_dashboard"),
            fetch_redirect_response=True,
        )

    def test_real_authentication_redirects_passenger_to_passenger_dashboard(self):
        passager = Utilisateur.objects.create_user(
            username="passager-real-login",
            password="Covoiturage-2026!",
            role=Utilisateur.Role.PASSAGER,
        )
        response = self.client.post(
            reverse("connexion"),
            {"username": passager.username, "password": "Covoiturage-2026!"},
            follow=True,
        )
        self.assertRedirects(
            response,
            reverse("passager_dashboard"),
            fetch_redirect_response=True,
        )

    def test_conductor_and_passenger_cannot_open_custom_admin_dashboard(self):
        for role, username in (
            (Utilisateur.Role.CONDUCTEUR, "conducteur-no-admin"),
            (Utilisateur.Role.PASSAGER, "passager-no-admin"),
        ):
            with self.subTest(role=role):
                user = Utilisateur.objects.create_user(
                    username=username,
                    password="Covoiturage-2026!",
                    role=role,
                )
                self.client.post(
                    reverse("connexion"),
                    {"username": username, "password": "Covoiturage-2026!"},
                )
                response = self.client.get(reverse("admin_dashboard"))
                self.assertRedirects(
                    response,
                    reverse("tableau_bord"),
                    fetch_redirect_response=False,
                )
                self.client.logout()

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
