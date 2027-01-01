from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from trajets.models import Ligne, Trajet, Variante
from utilisateurs.models import Personne
from vehicules.models import Vehicule
from .models import Avis, EvaluationVehicule, Incident, Paiement, Reservation
from .services import cloturer_trajets_echus, creer_reservation


class ReservationTest(TestCase):
    def setUp(self):
        self.conducteur = Personne.objects.create_user(
            username="conducteur",
            password="Mot-de-passe-123!",
            role=Personne.Role.CONDUCTEUR,
        )
        self.vehicule = Vehicule.objects.create(
            conducteur=self.conducteur,
            marque="Toyota",
            modele="Corolla",
            couleur="Blanche",
            immatriculation="LT-001",
            capacite_max=2,
        )
        self.ligne = Ligne.objects.create(
            nom="Leboudi ↔ Poste central",
            origine="Leboudi",
            destination="Poste central",
        )
        self.variante = Variante.objects.create(
            ligne=self.ligne,
            nom="Variante 1",
        )
        now = timezone.now()
        self.trajet = Trajet.objects.create(
            conducteur=self.conducteur,
            vehicule=self.vehicule,
            ligne=self.ligne,
            variante=self.variante,
            depart_prevu=now + timedelta(hours=2),
            echeance=now + timedelta(hours=4),
            places_disponibles=1,
            prix=1000,
        )

    def test_reservation_attribue_place_et_refuse_vehicule_complet(self):
        passager = Personne.objects.create_user(
            username="passager",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        reservation = creer_reservation(passager, self.trajet)
        self.assertEqual(reservation.ordre_arrivee, 1)
        self.trajet.refresh_from_db()
        self.assertEqual(self.trajet.places_disponibles, 0)
        self.assertEqual(self.trajet.statut, Trajet.Statut.COMPLET)

        autre_passager = Personne.objects.create_user(
            username="autre-passager",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        with self.assertRaises(ValueError):
            creer_reservation(autre_passager, self.trajet)

    def test_reservation_refuse_un_trajet_deja_commence(self):
        passager = Personne.objects.create_user(
            username="passager-retard",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        self.trajet.depart_prevu = timezone.now() - timedelta(minutes=1)
        self.trajet.save(update_fields=["depart_prevu"])

        with self.assertRaisesMessage(ValueError, "Ce trajet a déjà commencé ou est passé."):
            creer_reservation(passager, self.trajet)

        self.trajet.refresh_from_db()
        self.assertEqual(self.trajet.places_disponibles, 1)

    def test_espaces_passager_et_conducteur_rendent_une_reservation_sans_paiement(self):
        passager = Personne.objects.create_user(
            username="passager-sans-paiement",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        reservation = creer_reservation(passager, self.trajet)

        self.client.force_login(passager)
        reponse_passager = self.client.get(reverse("passager_dashboard"))
        self.assertEqual(reponse_passager.status_code, 200)
        self.assertContains(reponse_passager, str(reservation.ordre_arrivee))

        self.client.force_login(self.conducteur)
        reponse_conducteur = self.client.get(reverse("conducteur_dashboard"))
        self.assertEqual(reponse_conducteur.status_code, 200)
        self.assertContains(reponse_conducteur, passager.username)

    def test_cloture_ne_depends_pas_du_paiement(self):
        passager = Personne.objects.create_user(
            username="passager-cloture",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        reservation = creer_reservation(passager, self.trajet)
        self.trajet.echeance = timezone.now() - timedelta(minutes=1)
        self.trajet.save(update_fields=["echeance"])

        self.assertEqual(cloturer_trajets_echus(), 1)
        self.trajet.refresh_from_db()
        reservation.refresh_from_db()
        self.assertEqual(self.trajet.statut, Trajet.Statut.TERMINE)
        self.assertEqual(reservation.statut, reservation.Statut.TERMINEE)

    def test_historique_reste_lie_a_la_reservation_et_au_passager(self):
        passager = Personne.objects.create_user(
            username="passager-historique",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        reservation = creer_reservation(passager, self.trajet)
        Paiement.objects.create(
            reservation=reservation,
            montant=reservation.prix,
            confirmation_passager=True,
            confirmation_conducteur=True,
        )
        Incident.objects.create(
            auteur=passager,
            reservation=reservation,
            type=Incident.Type.RETARD,
            description="Retard constaté.",
        )
        Avis.objects.create(
            reservation=reservation,
            note=5,
            commentaire="Conducteur fiable.",
        )
        EvaluationVehicule.objects.create(
            reservation=reservation,
            note=4,
            commentaire="Véhicule confortable.",
        )

        self.trajet.echeance = timezone.now() - timedelta(minutes=1)
        self.trajet.save(update_fields=["echeance"])
        cloturer_trajets_echus()

        reservation.refresh_from_db()
        self.assertEqual(reservation.passager, passager)
        self.assertEqual(reservation.statut, Reservation.Statut.TERMINEE)
        self.assertEqual(reservation.paiement.montant, reservation.prix)
        self.assertEqual(reservation.incidents.get().auteur, passager)
        self.assertEqual(reservation.avis.note, 5)
        self.assertEqual(reservation.evaluation_vehicule.note, 4)

    def test_confirmations_sont_uniquement_autorisees_en_post(self):
        passager = Personne.objects.create_user(
            username="passager-actions",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        reservation = creer_reservation(passager, self.trajet)
        self.client.force_login(passager)

        prise_url = reverse("confirmer_prise", args=[reservation.pk])
        paiement_url = reverse("confirmer_paiement", args=[reservation.pk])
        self.assertEqual(self.client.get(prise_url).status_code, 405)
        self.assertEqual(self.client.get(paiement_url).status_code, 405)

        self.assertEqual(self.client.post(prise_url).status_code, 302)
        self.assertEqual(self.client.post(paiement_url).status_code, 302)
        reservation.refresh_from_db()
        self.assertTrue(reservation.confirmation_passager)
        self.assertTrue(reservation.paiement.confirmation_passager)
