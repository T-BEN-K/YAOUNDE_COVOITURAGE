from django.test import TestCase, override_settings
from django.urls import reverse
from utilisateurs.models import Utilisateur
from .forms import VehiculeForm


class VehiculeCategoryTest(TestCase):
    @override_settings(MEDIA_UPLOADS_ENABLED=False)
    def test_vehicle_photo_field_is_disabled_without_persistent_media_storage(self):
        form = VehiculeForm()

        self.assertNotIn("photo", form.fields)

    @override_settings(MEDIA_UPLOADS_ENABLED=False)
    def test_admin_vehicle_form_cannot_upload_photo_without_persistent_storage(self):
        admin = Utilisateur.objects.create_superuser(
            username="media-admin",
            email="media-admin@example.com",
            password="Test-123456!",
        )
        self.client.force_login(admin)

        response = self.client.get(reverse("admin:vehicules_vehicule_add"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'name="photo"')

    def test_category_is_derived_from_configured_vehicle_criteria(self):
        conducteur = Utilisateur.objects.create_user(
            username="driver-category",
            password="Test-123456!",
            role=Utilisateur.Role.CONDUCTEUR,
        )
        form = VehiculeForm(data={
            "marque": "Toyota",
            "modele": "Corolla",
            "couleur": "Gris",
            "immatriculation": "CATEGORY-01",
            "capacite_max": 4,
            "espace_interieur": 85,
            "etat_general": 85,
            "proprete": 85,
            "confort": 85,
        })
        self.assertTrue(form.is_valid(), form.errors)
        vehicule = form.save(conducteur=conducteur)
        self.assertEqual(vehicule.categorie.nom, "PRESTIGE")
        self.assertNotIn("categorie", form.fields)

    def test_vehicle_capacity_cannot_exceed_five_passengers(self):
        conducteur = Utilisateur.objects.create_user(
            username="driver-capacity",
            password="Test-123456!",
            role=Utilisateur.Role.CONDUCTEUR,
        )
        form = VehiculeForm(data={
            "marque": "Toyota",
            "modele": "Corolla",
            "couleur": "Gris",
            "immatriculation": "CAPACITY-06",
            "capacite_max": 6,
            "espace_interieur": 50,
            "etat_general": 50,
            "proprete": 50,
            "confort": 50,
        })
        self.assertFalse(form.is_valid())
        self.assertIn("capacite_max", form.errors)
