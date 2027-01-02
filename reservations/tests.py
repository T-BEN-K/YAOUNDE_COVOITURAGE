import importlib
from datetime import timedelta

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from trajets.models import Disponibilite, Ligne, Trajet, Variante
from utilisateurs.models import Personne
from vehicules.models import Vehicule
from .models import Avis, EvaluationVehicule, Incident, Paiement, Reservation
from .services import (
    annuler_reservation,
    cloturer_trajets_echus,
    confirmer_prise_en_charge,
    creer_reservation,
)
from trajets.services import demarrer_trajet


class MigrationSchemaDriftTest(TransactionTestCase):
    def test_migration_0010_ignore_une_colonne_deja_presente(self):
        migration_module = importlib.import_module(
            "reservations.migrations.0010_incident_traite_le_incident_traite_par_and_more",
        )
        migration = migration_module.Migration(
            "0010_incident_traite_le_incident_traite_par_and_more",
            "reservations",
        )
        operation = next(
            operation
            for operation in migration.operations
            if operation.model_name == "reservation"
            and operation.name == "confirmation_conducteur_le"
        )
        executor = MigrationExecutor(connection)
        from_state = executor.loader.project_state(
            [("reservations", "0009_colonnes_legacy_insertions")],
        )
        to_state = executor.loader.project_state()

        with connection.schema_editor() as schema_editor:
            operation.database_forwards(
                "reservations",
                schema_editor,
                from_state,
                to_state,
            )

        with connection.cursor() as cursor:
            columns = {
                column.name
                for column in connection.introspection.get_table_description(
                    cursor,
                    "reservations_reservation",
                )
            }
        self.assertIn("confirmation_conducteur_le", columns)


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
            distance_totale=15,
            duree_estimee_minutes=60,
            tarif=1000,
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
        self.assertEqual(reservation.itineraire_snapshot["distance_km"], "15.00")
        self.assertEqual(
            reservation.itineraire_snapshot["duree_estimee_minutes"],
            60,
        )
        self.assertEqual(reservation.itineraire_snapshot["prix"], "1000.00")
        self.assertEqual(
            reservation.itineraire_snapshot["vehicule"]["immatriculation"],
            self.vehicule.immatriculation,
        )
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

    def test_annulation_libere_les_places_et_conserve_la_reservation(self):
        passager = Personne.objects.create_user(
            username="passager-annulation",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        reservation = creer_reservation(passager, self.trajet)

        annuler_reservation(reservation)

        reservation.refresh_from_db()
        self.trajet.refresh_from_db()
        self.assertEqual(reservation.statut, Reservation.Statut.ANNULEE)
        self.assertEqual(self.trajet.places_disponibles, 1)
        self.assertEqual(self.trajet.statut, Trajet.Statut.OUVERT)
        self.assertTrue(Reservation.objects.filter(pk=reservation.pk).exists())

    def test_annulation_refusee_apres_le_depart_sans_liberer_de_place(self):
        passager = Personne.objects.create_user(
            username="passager-annulation-tardive",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        reservation = creer_reservation(passager, self.trajet)
        self.trajet.depart_prevu = timezone.now() - timedelta(minutes=1)
        self.trajet.save(update_fields=["depart_prevu"])

        with self.assertRaisesMessage(ValueError, "Ce trajet a commencé"):
            annuler_reservation(reservation)

        reservation.refresh_from_db()
        self.trajet.refresh_from_db()
        self.assertEqual(reservation.statut, Reservation.Statut.ATTRIBUEE)
        self.assertEqual(self.trajet.places_disponibles, 0)

    def test_annulation_http_reservee_au_passager_et_post_uniquement(self):
        passager = Personne.objects.create_user(
            username="passager-annulation-http",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        autre_passager = Personne.objects.create_user(
            username="autre-annulation-http",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        reservation = creer_reservation(passager, self.trajet)
        url = reverse("annuler_reservation", args=[reservation.pk])

        self.client.force_login(autre_passager)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url)
        reservation.refresh_from_db()
        self.trajet.refresh_from_db()
        self.assertEqual(reservation.statut, Reservation.Statut.ATTRIBUEE)
        self.assertEqual(self.trajet.places_disponibles, 0)

        self.client.force_login(passager)
        response = self.client.post(url)
        self.assertRedirects(response, reverse("passager_dashboard"))
        reservation.refresh_from_db()
        self.trajet.refresh_from_db()
        self.assertEqual(reservation.statut, Reservation.Statut.ANNULEE)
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
        self.trajet.statut = Trajet.Statut.EN_COURS
        self.trajet.commence_le = timezone.now() - timedelta(minutes=10)
        self.trajet.depart_prevu = timezone.now() - timedelta(hours=1)
        self.trajet.save(
            update_fields=["statut", "commence_le", "depart_prevu"],
        )
        reservation.confirmation_passager = True
        reservation.confirmation_conducteur = True
        reservation.prise_en_charge = True
        reservation.statut = Reservation.Statut.EN_COURS
        reservation.save(
            update_fields=[
                "confirmation_passager",
                "confirmation_conducteur",
                "prise_en_charge",
                "statut",
            ],
        )
        self.trajet.echeance = timezone.now() - timedelta(minutes=1)
        self.trajet.save(update_fields=["echeance"])

        self.assertEqual(cloturer_trajets_echus(), 1)
        self.trajet.refresh_from_db()
        reservation.refresh_from_db()
        self.assertEqual(self.trajet.statut, Trajet.Statut.TERMINE)
        self.assertEqual(reservation.statut, reservation.Statut.TERMINEE)

    def test_cloture_annule_un_depart_sans_reservation_et_libere_la_disponibilite(self):
        self.trajet.depart_prevu = timezone.now() - timedelta(minutes=1)
        self.trajet.save(update_fields=["depart_prevu"])
        disponibilite = Disponibilite.objects.create(
            conducteur=self.conducteur,
            ligne=self.ligne,
            variante=self.variante,
            vehicule=self.vehicule,
            depart_prevu=self.trajet.depart_prevu,
        )

        self.assertEqual(cloturer_trajets_echus(), 1)

        self.trajet.refresh_from_db()
        disponibilite.refresh_from_db()
        self.assertEqual(self.trajet.statut, Trajet.Statut.ANNULE)
        self.assertFalse(disponibilite.active)

    def test_historique_reste_lie_a_la_reservation_et_au_passager(self):
        passager = Personne.objects.create_user(
            username="passager-historique",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        reservation = creer_reservation(passager, self.trajet)
        self.trajet.statut = Trajet.Statut.EN_COURS
        self.trajet.commence_le = timezone.now() - timedelta(minutes=10)
        self.trajet.depart_prevu = timezone.now() - timedelta(hours=1)
        self.trajet.save(
            update_fields=["statut", "commence_le", "depart_prevu"],
        )
        reservation.confirmation_passager = True
        reservation.confirmation_conducteur = True
        reservation.prise_en_charge = True
        reservation.statut = Reservation.Statut.EN_COURS
        reservation.save(
            update_fields=[
                "confirmation_passager",
                "confirmation_conducteur",
                "prise_en_charge",
                "statut",
            ],
        )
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

        self.client.post(paiement_url)
        self.assertFalse(Paiement.objects.filter(reservation=reservation).exists())
        self.assertEqual(self.client.post(prise_url).status_code, 302)
        reservation.refresh_from_db()
        self.assertIsNotNone(reservation.confirmation_passager_le)
        self.assertIsNone(reservation.confirmation_conducteur_le)
        self.assertFalse(reservation.prise_en_charge)

        self.client.force_login(self.conducteur)
        self.assertEqual(self.client.post(prise_url).status_code, 302)
        reservation.refresh_from_db()
        self.assertTrue(reservation.prise_en_charge)
        self.assertIsNotNone(reservation.confirmation_conducteur_le)

        self.client.force_login(passager)
        self.assertEqual(self.client.post(paiement_url).status_code, 302)
        paiement = Paiement.objects.get(reservation=reservation)
        self.assertIsNotNone(paiement.confirmation_passager_le)
        self.assertIsNone(paiement.confirme_le)

        self.client.force_login(self.conducteur)
        self.assertEqual(self.client.post(paiement_url).status_code, 302)
        paiement.refresh_from_db()
        self.assertIsNotNone(paiement.confirmation_conducteur_le)
        self.assertIsNotNone(paiement.confirme_le)

    def test_trajet_ne_demarre_qu_apres_une_prise_en_charge_confirmee(self):
        passager = Personne.objects.create_user(
            username="passager-demarrage",
            password="Mot-de-passe-123!",
            role=Personne.Role.PASSAGER,
        )
        reservation = creer_reservation(passager, self.trajet)
        self.trajet.depart_prevu = timezone.now() - timedelta(minutes=1)
        self.trajet.save(update_fields=["depart_prevu"])
        with self.assertRaisesMessage(ValueError, "doit confirmer sa présence"):
            demarrer_trajet(self.trajet, self.conducteur)

        confirmer_prise_en_charge(reservation, passager)
        with self.assertRaisesMessage(ValueError, "doit confirmer sa présence"):
            demarrer_trajet(self.trajet, self.conducteur)

        confirmer_prise_en_charge(reservation, self.conducteur)
        trajet = demarrer_trajet(self.trajet, self.conducteur)

        reservation.refresh_from_db()
        self.assertEqual(trajet.statut, Trajet.Statut.EN_COURS)
        self.assertIsNotNone(trajet.commence_le)
        self.assertEqual(reservation.statut, Reservation.Statut.EN_COURS)

    def test_demarrage_http_est_post_uniquement(self):
        url = reverse("demarrer_trajet", args=[self.trajet.pk])
        self.client.force_login(self.conducteur)

        self.assertEqual(self.client.get(url).status_code, 405)
