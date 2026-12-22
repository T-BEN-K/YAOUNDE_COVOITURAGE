import os
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from gestion.forms import AdminUtilisateurForm
from .models import Conducteur, Passager, Personne
from .services import peut_suspendre


class AdministrationUtilisateurTest(TestCase):
    def setUp(self):
        self.admin = Personne.objects.create_user(
            username="admin",
            password="Mot-de-passe-123!",
            role=Personne.Role.ADMINISTRATEUR,
            is_staff=True,
            is_superuser=True,
        )

    def test_administrateur_ne_peut_pas_se_suspendre(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("admin_utilisateurs"),
            {
                "action": "suspendre",
                "utilisateur_id": self.admin.pk,
            },
        )
        self.assertEqual(response.status_code, 302)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
        self.assertFalse(peut_suspendre(self.admin, self.admin))

    def test_un_autre_administrateur_peut_etre_suspendu_si_un_autre_reste_actif(self):
        autre = Personne.objects.create_user(
            username="autre-admin",
            password="Mot-de-passe-123!",
            role=Personne.Role.ADMINISTRATEUR,
            is_staff=True,
        )
        self.assertTrue(peut_suspendre(self.admin, autre))

    def test_formulaire_admin_ne_modifie_pas_is_active(self):
        self.assertNotIn("is_active", AdminUtilisateurForm().fields)

    def test_dernier_administrateur_actif_ne_peut_pas_etre_suspendu(self):
        self.admin.is_active = False
        self.admin.save(update_fields=["is_active"])
        cible = Personne.objects.create_user(
            username="dernier-admin",
            password="Mot-de-passe-123!",
            role=Personne.Role.ADMINISTRATEUR,
            is_staff=True,
        )
        self.assertFalse(peut_suspendre(self.admin, cible))


class EnsureAdminTest(TestCase):
    def test_conducteur_et_passager_heritent_de_personne(self):
        self.assertTrue(issubclass(Conducteur, Personne))
        self.assertTrue(issubclass(Passager, Personne))

    def test_compte_existant_conserve_son_mot_de_passe(self):
        ancien_mot_de_passe = "Ancien-mot-de-passe-123!"
        autre_mot_de_passe = "Nouveau-mot-de-passe-456!"
        admin = Personne.objects.create_user(
            username="admin-existant",
            password=ancien_mot_de_passe,
            role=Personne.Role.ADMINISTRATEUR,
        )
        environment = {
            "DJANGO_ADMIN_USERNAME": admin.username,
            "DJANGO_ADMIN_PASSWORD": autre_mot_de_passe,
            "DJANGO_ADMIN_EMAIL": "admin@example.com",
        }

        with patch.dict(os.environ, environment, clear=False):
            call_command("ensure_admin")

        admin.refresh_from_db()
        self.assertTrue(admin.check_password(ancien_mot_de_passe))
        self.assertFalse(admin.check_password(autre_mot_de_passe))

    def test_compte_absent_est_cree_avec_le_mot_de_passe_env(self):
        mot_de_passe = "Mot-de-passe-admin-123!"
        environment = {
            "DJANGO_ADMIN_USERNAME": "admin-cree",
            "DJANGO_ADMIN_PASSWORD": mot_de_passe,
            "DJANGO_ADMIN_EMAIL": "admin-cree@example.com",
        }

        with patch.dict(os.environ, environment, clear=False):
            call_command("ensure_admin")

        admin = Personne.objects.get(username="admin-cree")
        self.assertTrue(admin.check_password(mot_de_passe))
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)
        self.assertTrue(admin.est_administrateur())

    def test_inscription_cree_le_profil_du_role(self):
        response = self.client.post(
            reverse("inscription"),
            {
                "username": "nouveau-passager",
                "first_name": "Nouveau",
                "last_name": "Passager",
                "sexe": "Homme",
                "age": 25,
                "telephone": "690000001",
                "role": Personne.Role.PASSAGER,
                "password1": "Mot-de-passe-123!",
                "password2": "Mot-de-passe-123!",
            },
        )

        self.assertEqual(response.status_code, 302)
        utilisateur = Personne.objects.get(username="nouveau-passager")
        self.assertTrue(utilisateur.est_passager())
        self.assertTrue(hasattr(utilisateur, "profil_passager"))
