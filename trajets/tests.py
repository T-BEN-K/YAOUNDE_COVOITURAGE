from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from utilisateurs.models import Personne
from vehicules.models import Vehicule
from .forms import TrajetForm
from .models import Etape, Ligne, Trajet, Variante, VarianteEtape
from .services import etapes_du_trajet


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
