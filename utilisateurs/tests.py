import os
from unittest.mock import patch

from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from gestion.forms import AdminUtilisateurForm
from .forms import ConnexionForm
from .models import Conducteur, Passager, Personne
from .services import role_modifiable
from vehicules.models import Vehicule


class AdministrationUtilisateurTest(TestCase):
    def setUp(self):
        self.admin = Personne.objects.create_user(
            username="admin",
            password="Mot-de-passe-123!",
            role=Personne.Role.ADMINISTRATEUR,
            is_staff=True,
            is_superuser=True,
        )

    def test_admin_peut_modifier_suspendre_et_reactiver_un_autre_compte(self):
        cible = Personne.objects.create_user(
            username="compte-actif",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        self.client.force_login(self.admin)
        reponse_liste = self.client.get(reverse("admin_utilisateurs"))
        self.assertContains(reponse_liste, "Suspendre")

        response = self.client.post(
            reverse("admin_utilisateurs"),
            {
                "utilisateur_id": cible.pk,
                "first_name": "Compte",
                "last_name": "Modifié",
                "email": "compte@example.com",
                "telephone": "690000001",
                "role": cible.role,
            },
        )
        self.assertRedirects(response, reverse("admin_utilisateurs"))
        cible.refresh_from_db()
        self.assertEqual(cible.first_name, "Compte")
        self.assertEqual(cible.email, "compte@example.com")

        response = self.client.post(
            reverse("admin_utilisateurs"),
            {
                "action": "suspendre",
                "utilisateur_id": cible.pk,
            },
        )
        self.assertRedirects(response, reverse("admin_utilisateurs"))
        cible.refresh_from_db()
        self.assertFalse(cible.is_active)

        response = self.client.post(
            reverse("admin_utilisateurs"),
            {"action": "reactiver", "utilisateur_id": cible.pk},
        )
        self.assertRedirects(response, reverse("admin_utilisateurs"))
        cible.refresh_from_db()
        self.assertTrue(cible.is_active)

    def test_admin_ne_peut_pas_modifier_ou_suspendre_son_propre_compte_ici(self):
        self.client.force_login(self.admin)
        reponse_liste = self.client.get(reverse("admin_utilisateurs"))
        self.assertContains(reponse_liste, "Votre compte se modifie depuis Profil.")
        self.assertNotContains(reponse_liste, "Suspendre")
        self.assertNotContains(reponse_liste, "Réactiver")
        self.assertNotContains(reponse_liste, "Modifier</a>")
        self.assertNotContains(
            reponse_liste,
            f'?utilisateur_id={self.admin.pk}&amp;page=',
        )
        self.assertRedirects(
            self.client.get(
                reverse("admin_utilisateurs"),
                {"utilisateur_id": self.admin.pk},
            ),
            reverse("profil"),
        )

        response = self.client.post(
            reverse("admin_utilisateurs"),
            {
                "utilisateur_id": self.admin.pk,
                "action": "suspendre",
                "first_name": "Modification interdite",
                "role": Personne.Role.PASSAGER,
            },
        )
        self.assertRedirects(response, reverse("profil"))
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
        self.assertEqual(self.admin.role, Personne.Role.ADMINISTRATEUR)
        self.assertNotEqual(self.admin.first_name, "Modification interdite")

    def test_suspension_bloque_les_sessions_et_la_connexion(self):
        cible = Personne.objects.create_user(
            username="compte-a-suspendre",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        self.client.force_login(self.admin)
        client_cible = Client()
        client_cible.force_login(cible)

        self.client.post(
            reverse("admin_utilisateurs"),
            {"action": "suspendre", "utilisateur_id": cible.pk},
        )

        response = client_cible.get(reverse("profil"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("connexion")))

        client_nouveau = Client()
        response = client_nouveau.post(
            reverse("connexion"),
            {"username": cible.username, "password": "Mot-de-passe-123!"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(client_nouveau.session.get("_auth_user_id"))

    def test_formulaire_admin_ne_modifie_pas_is_active(self):
        self.assertNotIn("is_active", AdminUtilisateurForm().fields)

    def test_role_d_un_conducteur_avec_vehicule_ne_peut_pas_changer(self):
        conducteur = Personne.objects.create_user(
            username="conducteur-avec-vehicule",
            password="Mot-de-passe-123!",
            role=Personne.Role.CONDUCTEUR,
        )
        Vehicule.objects.create(
            conducteur=conducteur,
            marque="Toyota",
            modele="Corolla",
            couleur="Blanche",
            immatriculation="LT-GARDE",
            capacite_max=4,
        )
        self.assertEqual(conducteur.vehicules.count(), 1)
        self.assertFalse(role_modifiable(conducteur))
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("admin_utilisateurs"),
            {
                "utilisateur_id": conducteur.pk,
                "first_name": conducteur.first_name,
                "last_name": conducteur.last_name,
                "email": conducteur.email,
                "telephone": conducteur.telephone or "",
                "role": Personne.Role.PASSAGER,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("role", response.context["form"].errors)
        conducteur.refresh_from_db()
        self.assertEqual(conducteur.role, Personne.Role.CONDUCTEUR)


class ConnexionFormTest(TestCase):
    def test_libelles_de_connexion_sont_en_francais(self):
        response = self.client.get(reverse("connexion"))

        self.assertEqual(ConnexionForm().fields["password"].label, "Mot de passe")
        self.assertContains(response, "Mot de passe")
        self.assertNotContains(response, "Password")

    def test_connexion_et_redirection_sont_fonctionnelles_pour_chaque_role(self):
        utilisateurs = (
            (
                Personne.objects.create_user(
                    username="connexion-passager",
                    password="Mot-de-passe-123!",
                    role=Personne.Role.PASSAGER,
                ),
                "passager_dashboard",
                "Mon espace",
            ),
            (
                Personne.objects.create_user(
                    username="connexion-conducteur",
                    password="Mot-de-passe-123!",
                    role=Personne.Role.CONDUCTEUR,
                ),
                "conducteur_dashboard",
                "Espace conducteur",
            ),
            (
                Personne.objects.create_user(
                    username="connexion-administrateur",
                    password="Mot-de-passe-123!",
                    role=Personne.Role.ADMINISTRATEUR,
                    is_staff=True,
                ),
                "admin_dashboard",
                "Gestion de la plateforme",
            ),
        )

        for utilisateur, espace, titre in utilisateurs:
            with self.subTest(role=utilisateur.role):
                self.client.logout()
                response = self.client.post(
                    reverse("connexion"),
                    {
                        "username": utilisateur.username,
                        "password": "Mot-de-passe-123!",
                    },
                    follow=True,
                )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    response.redirect_chain,
                    [(reverse(espace), 302)],
                )
                self.assertContains(response, titre)

                response_routeur = self.client.get(reverse("tableau_bord"))
                self.assertRedirects(response_routeur, reverse(espace))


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

    def test_compte_admin_suspendu_n_est_pas_reactive_par_le_build(self):
        mot_de_passe = "Mot-de-passe-admin-123!"
        admin = Personne.objects.create_user(
            username="admin-suspendu",
            password=mot_de_passe,
            role=Personne.Role.ADMINISTRATEUR,
            is_active=False,
        )
        environment = {
            "DJANGO_ADMIN_USERNAME": admin.username,
            "DJANGO_ADMIN_PASSWORD": mot_de_passe,
            "DJANGO_ADMIN_EMAIL": "admin-suspendu@example.com",
        }

        with patch.dict(os.environ, environment, clear=False):
            call_command("ensure_admin")

        admin.refresh_from_db()
        self.assertFalse(admin.is_active)
        self.assertFalse(admin.is_superuser)
        self.assertEqual(admin.email, "")

    def test_telephone_peut_etre_partage_par_plusieurs_comptes(self):
        telephone = "690000002"
        Personne.objects.create_user(
            username="passager-telephone-1",
            password="Mot-de-passe-123!",
            telephone=telephone,
        )
        Personne.objects.create_user(
            username="passager-telephone-2",
            password="Mot-de-passe-123!",
            telephone=telephone,
        )

        self.assertEqual(Personne.objects.filter(telephone=telephone).count(), 2)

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
