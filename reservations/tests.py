from datetime import datetime, time, timedelta
from importlib import import_module
from types import SimpleNamespace
from unittest.mock import patch
from django.core.exceptions import PermissionDenied
from django.apps import apps
from django.db import IntegrityError, connection, transaction
from django.test import TestCase
from django.utils import timezone
from django.urls import reverse
from utilisateurs.models import Utilisateur
from vehicules.models import Categorie, EvaluationVehicule, Vehicule
from trajets.models import (
    Disponibilite,
    Etape,
    Ligne,
    RegleHoraire,
    Tarif,
    Variante,
    VarianteEtape,
    Trajet,
)
from trajets.services import publier_trajet
from .models import Avis, DemandeTrajet, Incident, Paiement, Reservation
from .services import (
    ReservationRefusee,
    annuler_reservation,
    attribuer_reservation,
    attribuer_demandes_disponibles,
    cloturer_demandes_expirees,
    cloturer_echeances,
    confirmer_paiement,
    confirmer_prise_en_charge,
    creer_demande_trajet,
    terminer_reservation,
)


class ReservationTest(TestCase):
    def setUp(self):
        self.conducteur = Utilisateur.objects.create_user(username="conducteur", password="Test-123456!", role=Utilisateur.Role.CONDUCTEUR)
        self.passager = Utilisateur.objects.create_user(username="passager", password="Test-123456!", role=Utilisateur.Role.PASSAGER)
        categorie, _ = Categorie.objects.get_or_create(nom=Categorie.Nom.ECO, defaults={"seuil_minimum": 0})
        self.vehicle = Vehicule.objects.create(
            conducteur=self.conducteur,
            marque="Toyota",
            modele="Corolla",
            couleur="Bleue",
            immatriculation="LT-TEST-01",
            capacite_max=2,
            categorie=categorie,
        )
        ligne = Ligne.objects.create(nom="Test")
        variante = Variante.objects.create(ligne=ligne, nom="Test", distance_totale=10)
        maintenant = timezone.now()
        heure_locale = timezone.localtime(maintenant).time().replace(tzinfo=None)
        if heure_locale >= time(18, 0):
            date_depart = timezone.localdate(maintenant) + timedelta(days=1)
            depart_prevu = timezone.make_aware(
                datetime.combine(date_depart, time(8, 30)),
                timezone.get_current_timezone(),
            )
        else:
            depart_prevu = maintenant + timedelta(hours=2)
        self.trajet = Trajet.objects.create(
            conducteur=self.conducteur,
            vehicule=self.vehicle,
            ligne=ligne,
            variante=variante,
            depart_prevu=depart_prevu,
            echeance=depart_prevu + timedelta(hours=1),
            places_disponibles=2,
        )

    def test_reservation_attribuee_dans_lordre(self):
        reservation = Reservation.objects.create(
            trajet=self.trajet,
            passager=self.passager,
            ordre_arrivee=1,
            categorie_acceptee=Categorie.Nom.ECO,
            prix=1000,
        )
        self.assertEqual(reservation.ordre_arrivee, 1)
        self.assertEqual(self.trajet.places_restantes(), 1)

    def test_passager_ne_peut_pas_reserver_deux_trajets_actifs(self):
        Reservation.objects.create(
            trajet=self.trajet,
            passager=self.passager,
            ordre_arrivee=1,
            categorie_acceptee=Categorie.Nom.ECO,
            prix=1000,
        )
        second_ligne = Ligne.objects.create(nom="Deuxième trajet")
        second_variante = Variante.objects.create(ligne=second_ligne, nom="Deuxième variante", distance_totale=8)
        second_trajet = Trajet.objects.create(
            conducteur=self.conducteur,
            vehicule=self.vehicle,
            ligne=second_ligne,
            variante=second_variante,
            depart_prevu=timezone.now() + timedelta(hours=4),
            echeance=timezone.now() + timedelta(hours=5),
            places_disponibles=2,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Reservation.objects.create(
                    trajet=second_trajet,
                    passager=self.passager,
                    ordre_arrivee=1,
                    categorie_acceptee=Categorie.Nom.ECO,
                    prix=1000,
                )

    def test_confirmation_prise_en_charge_refuse_get(self):
        reservation = Reservation.objects.create(
            trajet=self.trajet,
            passager=self.passager,
            ordre_arrivee=1,
            categorie_acceptee=Categorie.Nom.ECO,
            prix=1000,
        )
        self.client.force_login(self.passager)
        response = self.client.get(reverse("confirmer_prise_charge", args=[reservation.id, "passager"]))
        self.assertEqual(response.status_code, 405)
        reservation.refresh_from_db()
        self.assertFalse(reservation.confirmation_passager)

    def test_reservation_sans_tarif_est_refusee(self):
        self.client.force_login(self.passager)
        response = self.client.post(reverse("reserver", args=[self.trajet.id]))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Reservation.objects.filter(passager=self.passager).exists())

    def test_attribution_est_fifo_et_ne_depasse_pas_la_capacite_du_vehicule(self):
        self.trajet.places_disponibles = 5
        self.trajet.save(update_fields=["places_disponibles"])
        Tarif.objects.create(
            ligne=self.trajet.ligne,
            categorie=self.vehicle.categorie,
            prix=1000,
        )
        second_passager = Utilisateur.objects.create_user(
            username="passager-second",
            password="Test-123456!",
            role=Utilisateur.Role.PASSAGER,
        )
        third_passager = Utilisateur.objects.create_user(
            username="passager-third",
            password="Test-123456!",
            role=Utilisateur.Role.PASSAGER,
        )

        first = attribuer_reservation(self.passager, self.trajet.id)
        second = attribuer_reservation(second_passager, self.trajet.id)

        self.assertEqual([first.ordre_arrivee, second.ordre_arrivee], [1, 2])
        self.assertEqual(self.trajet.places_restantes(), 0)
        with self.assertRaises(ReservationRefusee):
            attribuer_reservation(third_passager, self.trajet.id)
        self.assertEqual(Reservation.objects.filter(trajet=self.trajet).count(), 2)

    def test_direct_booking_keeps_the_route_snapshot_after_route_edits(self):
        first_step = Etape.objects.create(
            ligne=self.trajet.ligne,
            nom="Origine",
            ordre=0,
        )
        last_step = Etape.objects.create(
            ligne=self.trajet.ligne,
            nom="Destination",
            ordre=1,
        )
        VarianteEtape.objects.create(
            variante=self.trajet.variante,
            etape=first_step,
            ordre=0,
        )
        VarianteEtape.objects.create(
            variante=self.trajet.variante,
            etape=last_step,
            ordre=1,
        )
        Tarif.objects.create(
            ligne=self.trajet.ligne,
            categorie=self.vehicle.categorie,
            prix=1000,
        )

        reservation = attribuer_reservation(self.passager, self.trajet.pk)

        self.assertEqual(
            reservation.itineraire_snapshot["etapes"],
            ["Origine", "Destination"],
        )
        VarianteEtape.objects.filter(variante=self.trajet.variante).delete()
        revised_step = Etape.objects.create(
            ligne=self.trajet.ligne,
            nom="Étape modifiée",
            ordre=0,
        )
        VarianteEtape.objects.create(
            variante=self.trajet.variante,
            etape=revised_step,
            ordre=0,
        )
        reservation.refresh_from_db()
        self.assertEqual(
            reservation.itineraire_snapshot["etapes"],
            ["Origine", "Destination"],
        )


class RequestQueueTest(TestCase):
    def setUp(self):
        self.passager_un = Utilisateur.objects.create_user(
            username="queue-passenger-1",
            password="Test-123456!",
            role=Utilisateur.Role.PASSAGER,
        )
        self.passager_deux = Utilisateur.objects.create_user(
            username="queue-passenger-2",
            password="Test-123456!",
            role=Utilisateur.Role.PASSAGER,
        )
        self.categorie, _ = Categorie.objects.get_or_create(
            nom=Categorie.Nom.ECO,
            defaults={"seuil_minimum": 0},
        )
        self.ligne = Ligne.objects.get(nom="Leboudi - Poste central")
        self.date_service = timezone.localdate() + timedelta(days=2)
        self.regle = RegleHoraire.objects.get(
            ligne=self.ligne,
            jour_semaine=self.date_service.weekday(),
            heure_ouverture=time(8, 0),
        )
        self.depart = timezone.make_aware(
            datetime.combine(self.date_service, self.regle.heure_premier_depart),
            timezone.get_current_timezone(),
        )
        self.maintenant_simule = timezone.make_aware(
            datetime.combine(self.date_service, self.regle.heure_ouverture),
            timezone.get_current_timezone(),
        ) - timedelta(hours=12)
        self.tarif, _ = Tarif.objects.get_or_create(
            ligne=self.ligne,
            categorie=self.categorie,
            defaults={"prix": 1000},
        )

    def _creer_demande(self, passager, regle_horaire_id="default"):
        if regle_horaire_id == "default":
            regle_horaire_id = self.regle.pk
        with patch("reservations.services.queue.timezone.now", return_value=self.maintenant_simule):
            return creer_demande_trajet(
                passager,
                self.ligne.pk,
                regle_horaire_id,
                self.date_service,
            )

    def _creer_trajet(self, suffixe, rang, *, regle=None):
        regle = regle or self.regle
        depart = timezone.make_aware(
            datetime.combine(self.date_service, regle.heure_premier_depart),
            timezone.get_current_timezone(),
        )
        conducteur = Utilisateur.objects.create_user(
            username=f"queue-driver-{suffixe}",
            password="Test-123456!",
            role=Utilisateur.Role.CONDUCTEUR,
        )
        vehicule = Vehicule.objects.create(
            conducteur=conducteur,
            marque="Toyota",
            modele="Yaris",
            couleur="Grise",
            immatriculation=f"QUEUE-{suffixe}",
            capacite_max=1,
            categorie=self.categorie,
            statut=Vehicule.Etat.VERIFIER,
        )
        variante = self.ligne.variantes.filter(active=True).first()
        trajet = Trajet.objects.create(
            conducteur=conducteur,
            vehicule=vehicule,
            ligne=self.ligne,
            variante=variante,
            depart_prevu=depart,
            reservations_ouvertes_le=timezone.now() - timedelta(minutes=1),
            echeance=depart + timedelta(minutes=60),
            places_disponibles=1,
        )
        Disponibilite.objects.create(
            conducteur=conducteur,
            ligne=self.ligne,
            vehicule=vehicule,
            regle_horaire=regle,
            trajet=trajet,
            depart_prevu=depart,
            date_service=self.date_service,
            date_declaration=timezone.now(),
            rang_file=rang,
        )
        return trajet

    def test_fifo_attribue_les_demandes_aux_vehicules_compatibles(self):
        first_request = self._creer_demande(self.passager_un)
        second_request = self._creer_demande(self.passager_deux)
        first_vehicle = self._creer_trajet("01", 1)

        with patch("reservations.services.queue.timezone.now", return_value=self.maintenant_simule):
            self.assertEqual(attribuer_demandes_disponibles(self.ligne, self.date_service, self.regle), 1)
        first_request.refresh_from_db()
        second_request.refresh_from_db()
        self.assertEqual(first_request.statut, DemandeTrajet.Statut.ATTRIBUEE)
        self.assertEqual(first_request.reservation.trajet_id, first_vehicle.pk)
        snapshot = first_request.reservation.itineraire_snapshot
        self.assertEqual(snapshot["ligne"], self.ligne.nom)
        self.assertTrue(snapshot["etapes"])
        self.assertEqual(second_request.statut, DemandeTrajet.Statut.EN_ATTENTE)

        VarianteEtape.objects.filter(variante=first_vehicle.variante).delete()
        revised_step = Etape.objects.create(
            ligne=self.ligne,
            nom="Étape modifiée après attribution",
            ordre=0,
        )
        VarianteEtape.objects.create(
            variante=first_vehicle.variante,
            etape=revised_step,
            ordre=0,
        )
        first_request.reservation.refresh_from_db()
        self.assertEqual(
            first_request.reservation.itineraire_snapshot["etapes"],
            snapshot["etapes"],
        )

        second_vehicle = self._creer_trajet("02", 2)
        with patch("reservations.services.queue.timezone.now", return_value=self.maintenant_simule):
            self.assertEqual(attribuer_demandes_disponibles(self.ligne, self.date_service, self.regle), 1)
        second_request.refresh_from_db()
        self.assertEqual(second_request.statut, DemandeTrajet.Statut.ATTRIBUEE)
        self.assertEqual(second_request.reservation.trajet_id, second_vehicle.pk)

    def test_annulation_libere_la_place_pour_le_prochain_passager(self):
        first_request = self._creer_demande(self.passager_un)
        second_request = self._creer_demande(self.passager_deux)
        trajet = self._creer_trajet("03", 1)
        with patch("reservations.services.queue.timezone.now", return_value=self.maintenant_simule):
            attribuer_demandes_disponibles(self.ligne, self.date_service, self.regle)

        first_request.refresh_from_db()
        second_request.refresh_from_db()
        annuler_reservation(self.passager_un, first_request.reservation_id)

        first_request.refresh_from_db()
        second_request.refresh_from_db()
        trajet.refresh_from_db()
        self.assertEqual(first_request.reservation.statut, Reservation.Statut.ANNULEE)
        self.assertEqual(second_request.statut, DemandeTrajet.Statut.ATTRIBUEE)
        self.assertEqual(second_request.reservation.trajet_id, trajet.pk)

    def test_demande_en_attente_empeche_une_attribution_parallele(self):
        self._creer_demande(self.passager_un)
        trajet = self._creer_trajet("04", 1)

        with self.assertRaises(ReservationRefusee):
            attribuer_reservation(self.passager_un, trajet.pk)

    def test_formulaire_passager_enregistre_affiche_et_annule_une_demande(self):
        self.client.force_login(self.passager_un)
        response = self.client.get(reverse("demander_trajet"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Demander une place")
        self.assertContains(response, f'data-ligne="{self.ligne.pk}"')

        with patch("reservations.services.queue.timezone.now", return_value=self.maintenant_simule):
            response = self.client.post(
                reverse("demander_trajet"),
                {
                    "ligne": self.ligne.pk,
                    "date_service": self.date_service.isoformat(),
                    "regle_horaire": "",
                },
            )
        self.assertRedirects(response, reverse("passager_dashboard"))
        demande = DemandeTrajet.objects.get(passager=self.passager_un)
        self.assertIsNone(demande.regle_horaire)
        response = self.client.get(reverse("passager_dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "File d'attente")

        response = self.client.post(reverse("annuler_demande", args=[demande.pk]))
        self.assertRedirects(response, reverse("passager_dashboard"))
        demande.refresh_from_db()
        self.assertEqual(demande.statut, DemandeTrajet.Statut.ANNULEE)

    def test_administration_affiche_les_demandes_en_attente_du_jour(self):
        self._creer_demande(self.passager_un)
        administrateur = Utilisateur.objects.create_user(
            username="queue-admin",
            password="Test-123456!",
            role=Utilisateur.Role.ADMINISTRATEUR,
        )
        self.client.force_login(administrateur)

        response = self.client.get(
            reverse("admin_files"),
            {"date": self.date_service.isoformat()},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Demandes passagers en attente")
        self.assertContains(response, self.passager_un.username)

    def test_publication_d_un_vehicule_attribue_automatiquement_la_file(self):
        demande = self._creer_demande(self.passager_un)
        conducteur = Utilisateur.objects.create_user(
            username="queue-published-driver",
            password="Test-123456!",
            role=Utilisateur.Role.CONDUCTEUR,
        )
        vehicule = Vehicule.objects.create(
            conducteur=conducteur,
            marque="Toyota",
            modele="Yaris",
            couleur="Grise",
            immatriculation="QUEUE-PUB-01",
            capacite_max=1,
            categorie=self.categorie,
            statut=Vehicule.Etat.VERIFIER,
        )
        self.ligne.duree_estimee_minutes = 60
        self.ligne.duree_embarquement_minutes = 10
        self.ligne.save(update_fields=["duree_estimee_minutes", "duree_embarquement_minutes"])
        variante = self.ligne.variantes.filter(active=True).first()

        with patch("reservations.services.queue.timezone.now", return_value=self.maintenant_simule):
            trajet = publier_trajet(
                conducteur,
                ligne=self.ligne,
                variante=variante,
                vehicule=vehicule,
                depart_prevu=self.depart,
            )

        demande.refresh_from_db()
        self.assertEqual(demande.statut, DemandeTrajet.Statut.ATTRIBUEE)
        self.assertEqual(demande.reservation.trajet_id, trajet.pk)

    def test_demande_expiree_est_cloturee_apres_sa_date_de_service(self):
        demande = self._creer_demande(self.passager_un)
        maintenant = timezone.make_aware(
            datetime.combine(self.date_service + timedelta(days=1), time(8, 0)),
            timezone.get_current_timezone(),
        )

        self.assertEqual(cloturer_demandes_expirees(maintenant), 1)
        demande.refresh_from_db()
        self.assertEqual(demande.statut, DemandeTrajet.Statut.EXPIREE)

    def test_demande_sans_preference_est_attribuee_au_depart_le_plus_tot(self):
        demande = self._creer_demande(self.passager_un, regle_horaire_id=None)
        tardive = RegleHoraire.objects.get(
            ligne=self.ligne,
            jour_semaine=self.date_service.weekday(),
            heure_ouverture=time(10, 0),
        )
        self._creer_trajet("LATE", 1, regle=tardive)
        premier_trajet = self._creer_trajet("EARLY", 1, regle=self.regle)

        with patch("reservations.services.queue.timezone.now", return_value=self.maintenant_simule):
            self.assertEqual(
                attribuer_demandes_disponibles(self.ligne, self.date_service, None),
                1,
            )

        demande.refresh_from_db()
        self.assertEqual(demande.statut, DemandeTrajet.Statut.ATTRIBUEE)
        self.assertEqual(demande.reservation.trajet_id, premier_trajet.pk)

    def test_demande_sans_preference_expire_a_la_fermeture_du_service(self):
        demande = self._creer_demande(self.passager_un, regle_horaire_id=None)
        fermeture = timezone.make_aware(
            datetime.combine(self.date_service, time(18, 0)),
            timezone.get_current_timezone(),
        )

        self.assertEqual(cloturer_demandes_expirees(fermeture), 1)
        demande.refresh_from_db()
        self.assertEqual(demande.statut, DemandeTrajet.Statut.EXPIREE)

    def test_demande_du_jour_refuse_une_tranche_dont_les_depart_sont_passes(self):
        date_du_jour = timezone.localdate()
        regle_du_jour = RegleHoraire.objects.get(
            ligne=self.ligne,
            jour_semaine=date_du_jour.weekday(),
            heure_ouverture=time(8, 0),
        )
        maintenant = timezone.make_aware(
            datetime.combine(date_du_jour, time(9, 30)),
            timezone.get_current_timezone(),
        )

        with patch("reservations.services.queue.timezone.now", return_value=maintenant):
            with self.assertRaisesRegex(ReservationRefusee, "plus de départ disponible"):
                creer_demande_trajet(
                    self.passager_un,
                    self.ligne.pk,
                    regle_du_jour.pk,
                    date_du_jour,
                )


class ReservationLifecycleTest(TestCase):
    def setUp(self):
        self.conducteur = Utilisateur.objects.create_user(
            username="conducteur-lifecycle",
            password="Test-123456!",
            role=Utilisateur.Role.CONDUCTEUR,
        )
        self.passager = Utilisateur.objects.create_user(
            username="passager-lifecycle",
            password="Test-123456!",
            role=Utilisateur.Role.PASSAGER,
        )
        categorie, _ = Categorie.objects.get_or_create(
            nom=Categorie.Nom.ECO,
            defaults={"seuil_minimum": 0},
        )
        self.vehicle = Vehicule.objects.create(
            conducteur=self.conducteur,
            marque="Toyota",
            modele="Corolla",
            couleur="Bleue",
            immatriculation="LT-LIFE-01",
            capacite_max=2,
            categorie=categorie,
        )
        ligne = Ligne.objects.create(nom="Test cycle de vie")
        variante = Variante.objects.create(ligne=ligne, nom="Test", distance_totale=10)
        self.trajet = Trajet.objects.create(
            conducteur=self.conducteur,
            vehicule=self.vehicle,
            ligne=ligne,
            variante=variante,
            depart_prevu=timezone.now() + timedelta(hours=2),
            echeance=timezone.now() + timedelta(hours=3),
            places_disponibles=2,
        )

    def test_reservation_refusee_avant_ouverture_et_a_partir_du_depart(self):
        self.trajet.reservations_ouvertes_le = timezone.now() + timedelta(minutes=30)
        self.trajet.save(update_fields=["reservations_ouvertes_le"])
        with self.assertRaises(ReservationRefusee):
            attribuer_reservation(self.passager, self.trajet.id)

        self.trajet.reservations_ouvertes_le = None
        self.trajet.depart_prevu = timezone.now()
        self.trajet.save(update_fields=["reservations_ouvertes_le", "depart_prevu"])
        with self.assertRaises(ReservationRefusee):
            attribuer_reservation(self.passager, self.trajet.id)

    def test_confirmations_des_deux_parties_demarrent_le_trajet(self):
        reservation = Reservation.objects.create(
            trajet=self.trajet,
            passager=self.passager,
            ordre_arrivee=1,
            categorie_acceptee=Categorie.Nom.ECO,
            prix=1000,
        )
        self.trajet.depart_prevu = timezone.now()
        self.trajet.echeance = timezone.now() + timedelta(minutes=45)
        self.trajet.save(update_fields=["depart_prevu", "echeance"])
        confirmer_prise_en_charge(reservation.id, self.conducteur, "conducteur")
        confirmer_prise_en_charge(reservation.id, self.passager, "passager")
        reservation.refresh_from_db()
        self.trajet.refresh_from_db()
        self.assertEqual(reservation.statut, Reservation.Statut.EN_COURS)
        self.assertIsNotNone(reservation.confirmation_passager_le)
        self.assertIsNotNone(reservation.confirmation_conducteur_le)
        self.assertIsNotNone(reservation.prise_en_charge_le)
        self.assertEqual(self.trajet.statut, Trajet.Statut.EN_COURS)

    def test_prise_en_charge_refusee_avant_ouverture_de_l_embarquement(self):
        reservation = Reservation.objects.create(
            trajet=self.trajet,
            passager=self.passager,
            ordre_arrivee=1,
            categorie_acceptee=Categorie.Nom.ECO,
            prix=1000,
        )
        with self.assertRaises(PermissionDenied):
            confirmer_prise_en_charge(reservation.id, self.passager, "passager")
        reservation.refresh_from_db()
        self.assertFalse(reservation.confirmation_passager)

    def test_fin_de_reservation_cloture_le_trajet_sans_autres_passagers(self):
        reservation = Reservation.objects.create(
            trajet=self.trajet,
            passager=self.passager,
            ordre_arrivee=1,
            categorie_acceptee=Categorie.Nom.ECO,
            statut=Reservation.Statut.EN_COURS,
            prix=1000,
        )
        disponibilite = Disponibilite.objects.create(
            conducteur=self.conducteur,
            ligne=self.trajet.ligne,
            vehicule=self.vehicle,
            depart_prevu=self.trajet.depart_prevu,
        )
        terminer_reservation(reservation.id, self.passager)
        reservation.refresh_from_db()
        self.trajet.refresh_from_db()
        disponibilite.refresh_from_db()
        self.assertEqual(reservation.statut, Reservation.Statut.TERMINEE)
        self.assertEqual(self.trajet.statut, Trajet.Statut.TERMINE)
        self.assertFalse(disponibilite.active)

    def test_reservation_ne_peut_pas_etre_terminee_avant_les_deux_confirmations(self):
        reservation = Reservation.objects.create(
            trajet=self.trajet,
            passager=self.passager,
            ordre_arrivee=1,
            categorie_acceptee=Categorie.Nom.ECO,
            statut=Reservation.Statut.CONFIRMEE,
            confirmation_passager=True,
            prix=1000,
        )
        with self.assertRaises(PermissionDenied):
            terminer_reservation(reservation.id, self.passager)

    def test_cloture_automatique_des_echeances(self):
        reservation = Reservation.objects.create(
            trajet=self.trajet,
            passager=self.passager,
            ordre_arrivee=1,
            categorie_acceptee=Categorie.Nom.ECO,
            prix=1000,
        )
        maintenant = self.trajet.echeance + timedelta(minutes=1)
        self.assertEqual(cloturer_echeances(maintenant), 1)
        reservation.refresh_from_db()
        self.trajet.refresh_from_db()
        self.assertEqual(reservation.statut, Reservation.Statut.ANNULEE)
        self.assertEqual(self.trajet.statut, Trajet.Statut.ANNULE)

    def test_cloture_automatique_termine_les_courses_deja_commencees(self):
        reservation = Reservation.objects.create(
            trajet=self.trajet,
            passager=self.passager,
            ordre_arrivee=1,
            categorie_acceptee=Categorie.Nom.ECO,
            statut=Reservation.Statut.EN_COURS,
            prise_en_charge=True,
            prix=1000,
        )
        self.trajet.statut = Trajet.Statut.EN_COURS
        self.trajet.echeance = timezone.now() - timedelta(minutes=1)
        self.trajet.save(update_fields=["statut", "echeance"])
        disponibilite = Disponibilite.objects.create(
            conducteur=self.conducteur,
            ligne=self.trajet.ligne,
            vehicule=self.vehicle,
            depart_prevu=self.trajet.depart_prevu,
        )

        self.assertEqual(cloturer_echeances(), 1)

        reservation.refresh_from_db()
        self.trajet.refresh_from_db()
        disponibilite.refresh_from_db()
        self.assertEqual(reservation.statut, Reservation.Statut.TERMINEE)
        self.assertEqual(self.trajet.statut, Trajet.Statut.TERMINE)
        self.assertFalse(disponibilite.active)

    def test_signaler_incident_depuis_la_vue_de_reservation(self):
        reservation = Reservation.objects.create(
            trajet=self.trajet,
            passager=self.passager,
            ordre_arrivee=1,
            categorie_acceptee=Categorie.Nom.ECO,
            prix=1000,
        )
        self.client.force_login(self.passager)
        response = self.client.post(
            reverse("signaler_incident"),
            {
                "reservation": reservation.id,
                "type": Incident.Type.RETARD,
                "motif": "Retard au départ",
                "explication": "Le trajet a commencé en retard.",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Incident.objects.filter(auteur=self.passager, reservation=reservation).exists())

    def test_evaluer_une_reservation_terminee(self):
        reservation = Reservation.objects.create(
            trajet=self.trajet,
            passager=self.passager,
            ordre_arrivee=1,
            categorie_acceptee=Categorie.Nom.ECO,
            statut=Reservation.Statut.TERMINEE,
            prix=1000,
        )
        self.client.force_login(self.passager)
        response = self.client.post(
            reverse("evaluer", args=[reservation.id]),
            {
                "note_conducteur": 5,
                "note_vehicule": 4,
                "commentaire_conducteur": "Ponctuel",
                "commentaire_vehicule": "Propre",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Avis.objects.filter(reservation=reservation, note=5).exists())
        self.assertTrue(EvaluationVehicule.objects.filter(reservation=reservation, note=4).exists())


class PaiementTest(TestCase):
    def setUp(self):
        self.conducteur = Utilisateur.objects.create_user(
            username="cd",
            password="Test-123456!",
            role=Utilisateur.Role.CONDUCTEUR,
        )
        self.passager = Utilisateur.objects.create_user(
            username="pg",
            password="Test-123456!",
            role=Utilisateur.Role.PASSAGER,
        )
        categorie, _ = Categorie.objects.get_or_create(
            nom=Categorie.Nom.ECO,
            defaults={"seuil_minimum": 0},
        )
        vehicule = Vehicule.objects.create(
            conducteur=self.conducteur,
            marque="Kia",
            modele="Picanto",
            couleur="Rouge",
            immatriculation="LT-PAY-01",
            capacite_max=3,
            categorie=categorie,
        )
        ligne = Ligne.objects.create(nom="Paiement")
        variante = Variante.objects.create(ligne=ligne, nom="Paiement", distance_totale=10)
        trajet = Trajet.objects.create(
            conducteur=self.conducteur,
            vehicule=vehicule,
            ligne=ligne,
            variante=variante,
            depart_prevu=timezone.now() + timedelta(hours=1),
            echeance=timezone.now() + timedelta(hours=2),
            places_disponibles=3,
        )
        self.reservation = Reservation.objects.create(
            trajet=trajet,
            passager=self.passager,
            ordre_arrivee=1,
            categorie_acceptee="ECO",
            prix=1500,
        )

    def test_paiement_visible_seulement_apres_double_confirmation(self):
        self.assertIsNone(confirmer_paiement(self.reservation.id, self.passager))
        self.assertFalse(Paiement.objects.filter(reservation=self.reservation).exists())
        self.reservation.refresh_from_db()
        self.assertTrue(self.reservation.confirmation_paiement_passager)

        paiement = confirmer_paiement(self.reservation.id, self.conducteur)
        self.assertIsNotNone(paiement)
        self.assertIsNotNone(paiement.confirme_le)
        self.assertTrue(paiement.confirmation_passager)
        self.assertTrue(paiement.confirmation_conducteur)
        self.assertEqual(
            confirmer_paiement(self.reservation.id, self.passager).pk,
            paiement.pk,
        )
        self.assertEqual(Paiement.objects.filter(reservation=self.reservation).count(), 1)

    def test_reservation_annulee_ne_peut_pas_generer_de_paiement(self):
        self.reservation.statut = Reservation.Statut.ANNULEE
        self.reservation.save(update_fields=["statut"])
        with self.assertRaises(PermissionDenied):
            confirmer_paiement(self.reservation.id, self.passager)
        self.assertFalse(Paiement.objects.filter(reservation=self.reservation).exists())

    def test_migration_reconstruit_les_confirmations_depuis_les_paiements_existants(self):
        Paiement.objects.create(
            reservation=self.reservation,
            conducteur=self.conducteur,
            passager=self.passager,
            montant=1500,
            confirmation_passager=True,
        )
        second_passager = Utilisateur.objects.create_user(
            username="pg-confirmed-payment",
            password="Test-123456!",
            role=Utilisateur.Role.PASSAGER,
        )
        confirmed_reservation = Reservation.objects.create(
            trajet=self.reservation.trajet,
            passager=second_passager,
            ordre_arrivee=2,
            categorie_acceptee="ECO",
            prix=1500,
        )
        Paiement.objects.create(
            reservation=confirmed_reservation,
            conducteur=self.conducteur,
            passager=second_passager,
            montant=1500,
            confirme_le=timezone.now(),
        )
        migration = import_module(
            "reservations.migrations.0005_reservation_confirmation_paiement_conducteur_and_more"
        )

        migration.backfill_payment_confirmations(
            apps,
            SimpleNamespace(connection=connection),
        )

        self.reservation.refresh_from_db()
        confirmed_reservation.refresh_from_db()
        self.assertTrue(self.reservation.confirmation_paiement_passager)
        self.assertFalse(self.reservation.confirmation_paiement_conducteur)
        self.assertTrue(confirmed_reservation.confirmation_paiement_passager)
        self.assertTrue(confirmed_reservation.confirmation_paiement_conducteur)

    def test_confirmation_de_paiement_est_protegee_et_post_only(self):
        route = reverse("confirmer_paiement", args=[self.reservation.id])
        self.client.force_login(self.passager)
        self.assertEqual(self.client.get(route).status_code, 405)
        self.assertEqual(self.client.post(route).status_code, 302)
        self.assertFalse(Paiement.objects.filter(reservation=self.reservation).exists())
        self.reservation.refresh_from_db()
        self.assertTrue(self.reservation.confirmation_paiement_passager)
        self.client.force_login(self.conducteur)
        self.assertEqual(self.client.post(route).status_code, 302)
        paiement = Paiement.objects.get(reservation=self.reservation)
        paiement.refresh_from_db()
        self.assertIsNotNone(paiement.confirme_le)

    def test_un_tiers_ne_peut_pas_confirmer_un_paiement(self):
        tiers = Utilisateur.objects.create_user(
            username="third-party",
            password="Test-123456!",
        )
        self.client.force_login(tiers)
        self.assertEqual(
            self.client.post(reverse("confirmer_paiement", args=[self.reservation.id])).status_code,
            302,
        )
        self.assertFalse(Paiement.objects.filter(reservation=self.reservation).exists())
