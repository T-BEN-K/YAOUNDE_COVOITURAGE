from datetime import datetime, time, timedelta
from decimal import Decimal
from importlib import import_module
from types import SimpleNamespace
from django.apps import apps
from django.db import connection
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from utilisateurs.models import Utilisateur
from vehicules.models import Categorie, Vehicule
from .forms import VarianteForm
from .models import Disponibilite, Etape, Ligne, RegleHoraire, Tarif, Trajet, Variante
from .services import (
    initialiser_horaires_ligne,
    initialiser_tarifs_ligne,
    proposer_depart,
    valider_depart_programme,
)


class TrajetPublishingTest(TestCase):
    def setUp(self):
        self.conducteur = Utilisateur.objects.create_user(
            username="driver-publish",
            password="Test-123456!",
            role=Utilisateur.Role.CONDUCTEUR,
        )
        categorie, _ = Categorie.objects.get_or_create(nom=Categorie.Nom.ECO, defaults={"seuil_minimum": 0})
        self.categorie = categorie
        self.vehicule = Vehicule.objects.create(
            conducteur=self.conducteur,
            marque="Toyota",
            modele="Yaris",
            couleur="Blanche",
            immatriculation="PUBLISH-01",
            capacite_max=3,
            categorie=categorie,
            statut=Vehicule.Etat.VERIFIER,
        )
        self.ligne = Ligne.objects.create(nom="Ligne publication")
        self.ligne.duree_estimee_minutes = 50
        self.ligne.duree_embarquement_minutes = 15
        self.ligne.save(update_fields=["duree_estimee_minutes", "duree_embarquement_minutes"])
        self.variante = Variante.objects.create(ligne=self.ligne, nom="Variante publication", distance_totale=12)
        local_now = timezone.localtime(timezone.now())
        self.depart_local = datetime.combine(local_now.date() + timedelta(days=1), time(8, 30))
        self.depart = timezone.make_aware(self.depart_local, timezone.get_current_timezone())
        RegleHoraire.objects.create(
            ligne=self.ligne,
            jour_semaine=self.depart.weekday(),
            heure_ouverture=time(7, 0),
            heure_fermeture=time(18, 0),
            heure_premier_depart=time(7, 0),
            intervalle_minutes=30,
            duree_estimee_minutes=50,
        )

    def test_driver_can_publish_on_an_authorized_time_slot(self):
        self.client.force_login(self.conducteur)
        response = self.client.post(reverse("publier_trajet"), {
            "ligne": self.ligne.id,
            "variante": self.variante.id,
            "vehicule": self.vehicule.id,
            "mode_programmation": "manuelle",
            "depart_prevu": self.depart_local.strftime("%Y-%m-%dT%H:%M"),
        })
        self.assertEqual(response.status_code, 302)
        trajet = Trajet.objects.get(ligne=self.ligne)
        self.assertEqual(trajet.echeance - trajet.depart_prevu, timedelta(minutes=65))
        self.assertEqual(trajet.duree_estimee_minutes, 50)
        self.assertEqual(trajet.duree_embarquement_minutes, 15)
        self.assertEqual(trajet.reservations_ouvertes_le, trajet.depart_prevu - timedelta(minutes=1440))
        disponibilite = Disponibilite.objects.get(conducteur=self.conducteur, depart_prevu=trajet.depart_prevu)
        self.assertEqual(disponibilite.rang_file, 1)
        self.assertEqual(disponibilite.trajet_id, trajet.id)

    def test_driver_cannot_publish_outside_configured_interval(self):
        self.client.force_login(self.conducteur)
        response = self.client.post(reverse("publier_trajet"), {
            "ligne": self.ligne.id,
            "variante": self.variante.id,
            "vehicule": self.vehicule.id,
            "mode_programmation": "manuelle",
            "depart_prevu": self.depart_local.replace(minute=20).strftime("%Y-%m-%dT%H:%M"),
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Trajet.objects.filter(ligne=self.ligne).exists())

    def test_search_shows_open_trips_with_price_and_available_seats(self):
        Tarif.objects.create(ligne=self.ligne, categorie=self.categorie, prix=2500)
        trajet = Trajet.objects.create(
            conducteur=self.conducteur,
            vehicule=self.vehicule,
            ligne=self.ligne,
            variante=self.variante,
            depart_prevu=self.depart,
            echeance=self.depart + timedelta(minutes=50),
            places_disponibles=self.vehicule.capacite_max + 2,
        )
        response = self.client.get(
            reverse("rechercher_trajets"),
            {"ligne": self.ligne.pk},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["trajets"]), 1)
        self.assertEqual(
            response.context["trajets"][0].places_restantes_calc,
            self.vehicule.capacite_max,
        )
        self.assertContains(response, "2500 FCFA")
        self.assertContains(response, "Conducteur")

    def test_search_hides_full_trips_and_rejects_invalid_line_filters(self):
        Trajet.objects.create(
            conducteur=self.conducteur,
            vehicule=self.vehicule,
            ligne=self.ligne,
            variante=self.variante,
            depart_prevu=self.depart,
            echeance=self.depart + timedelta(minutes=50),
            places_disponibles=self.vehicule.capacite_max,
            statut=Trajet.Statut.COMPLET,
        )
        response = self.client.get(
            reverse("rechercher_trajets"),
            {"ligne": self.ligne.pk},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["trajets"]), 0)
        invalid_filter_response = self.client.get(
            reverse("rechercher_trajets"),
            {"ligne": "pas-une-ligne"},
        )
        self.assertEqual(invalid_filter_response.status_code, 200)
        self.assertTrue(invalid_filter_response.context["filtre_invalide"])

    def test_search_requires_a_line_before_showing_variants_or_departures(self):
        response = self.client.get(reverse("rechercher_trajets"))

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context["ligne_selectionnee"])
        self.assertFalse(response.context["variantes"])
        self.assertFalse(response.context["trajets"])


class AssignmentRouteDataTest(TestCase):
    def test_assignment_routes_include_all_forward_and_return_options(self):
        routes = [
            (
                "Leboudi - Poste central",
                "Option 1",
                ["Leboudi", "Nkolbisson", "Carrefour Meec", "Mokolo", "Poste central"],
                [0, 4, 6, 4, 2],
                Decimal("16"),
            ),
            (
                "Leboudi - Poste central",
                "Option 2",
                ["Leboudi", "Nkolbisson", "Carrefour Meec", "Marché Melen", "Poste central"],
                [0, 4, 6, 1, 4],
                Decimal("15"),
            ),
            (
                "Leboudi - Poste central",
                "Option 3",
                ["Leboudi", "Carrefour Tsimi", "Carrefour Meec", "Marché Melen", "Poste central"],
                [0, 5, 5, 1, 4],
                Decimal("15"),
            ),
            (
                "Poste central - Leboudi",
                "Option 1",
                ["Poste central", "Mokolo", "Carrefour Meec", "Nkolbisson", "Leboudi"],
                [0, 2, 4, 6, 4],
                Decimal("16"),
            ),
            (
                "Poste central - Leboudi",
                "Option 2",
                ["Poste central", "Marché Melen", "Carrefour Meec", "Nkolbisson", "Leboudi"],
                [0, 4, 1, 6, 4],
                Decimal("15"),
            ),
            (
                "Poste central - Leboudi",
                "Option 3",
                ["Poste central", "Marché Melen", "Carrefour Meec", "Carrefour Tsimi", "Leboudi"],
                [0, 4, 1, 5, 5],
                Decimal("15"),
            ),
        ]

        for line_name, variant_name, expected_stops, expected_segments, expected_total in routes:
            with self.subTest(line=line_name, variant=variant_name):
                variant = Variante.objects.get(ligne__nom=line_name, nom=variant_name)
                self.assertEqual(variant.distance_totale, expected_total)
                self.assertEqual(
                    list(variant.etapes.order_by("ordre").values_list("nom", flat=True)),
                    expected_stops,
                )
                self.assertEqual(
                    list(
                        variant.etape_liaisons.order_by("ordre").values_list(
                            "distance_depuis_precedente",
                            flat=True,
                        )
                    ),
                    [Decimal(value) for value in expected_segments],
                )

        self.assertEqual(
            Variante.objects.filter(ligne__nom="Leboudi - Poste central").count(),
            3,
        )
        self.assertEqual(
            Variante.objects.filter(ligne__nom="Poste central - Leboudi").count(),
            3,
        )

    def test_nomayos_assignment_variant_is_seeded_without_adding_unverified_stops(self):
        expected = [
            "Nomayos",
            "Mendong",
            "Montée Jouvence",
            "Rond-point Express",
            "Biyem-Assi",
            "Obili",
            "Melen",
            "Carrefour EMIA",
            "Poste centrale",
        ]
        forward = Variante.objects.get(
            ligne__nom="Nomayos - Poste central",
            nom="Via Jouvence (cahier des charges)",
        )
        returning = Variante.objects.get(
            ligne__nom="Poste central - Nomayos",
            nom="Via Jouvence (retour à confirmer)",
        )

        self.assertEqual([step.nom for step in forward.etapes_ordonnees], expected)
        self.assertEqual(
            [step.nom for step in returning.etapes_ordonnees],
            list(reversed(expected)),
        )
        self.assertEqual(forward.statut_verification, Variante.StatutVerification.DOCUMENT)
        self.assertEqual(returning.statut_verification, Variante.StatutVerification.A_VERIFIER)
        self.assertIsNone(forward.duree_estimee_minutes)

    def test_passenger_selects_a_line_then_sees_its_ordered_route_variants(self):
        line = Ligne.objects.get(nom="Nomayos - Poste central")

        response = self.client.get(
            reverse("rechercher_trajets"),
            {"ligne": line.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["ligne_selectionnee"], line)
        self.assertContains(response, "Via Jouvence (cahier des charges)")
        self.assertContains(response, "Nomayos")
        self.assertContains(response, "Montée Jouvence")
        self.assertContains(response, "Rond-point Express")
        self.assertEqual(
            [
                step.nom
                for step in Variante.objects.get(
                    ligne=line,
                    nom="Via Jouvence (cahier des charges)",
                ).etapes_ordonnees
            ],
            [
                "Nomayos",
                "Mendong",
                "Montée Jouvence",
                "Rond-point Express",
                "Biyem-Assi",
                "Obili",
                "Melen",
                "Carrefour EMIA",
                "Poste centrale",
            ],
        )
        self.assertContains(response, "Parcours cité dans le devoir")

    def test_quatre_corridors_et_leurs_variantes_directionnelles_sont_initialises(self):
        routes = {
            "Nomayos": (
                (
                    "Nomayos", "Mendong", "Carrefour Biyem-Assi", "Obili", "Melen",
                    "Carrefour EMIA", "Poste centrale",
                ),
                (
                    "Nomayos", "Mendong", "Montée Jouvence", "Rond-point Express",
                    "Acacias", "Biyem-Assi", "Obili", "Melen", "Carrefour EMIA",
                    "Poste centrale",
                ),
                ("Nomayos", "Raccordement N3", "Mvan", "Nsam", "Mvog-Mbi", "Poste centrale"),
            ),
            "Soa": (
                ("Soa", "Emana", "Carrefour Etoudi", "Nlongkak", "Warda", "Poste centrale"),
                ("Soa", "Emana", "Omnisports", "Essos", "Elig-Edzoa", "Poste centrale"),
                ("Soa", "Emana", "Etoudi", "Bata Nlongkak", "Warda", "Poste centrale"),
            ),
            "Mbankomo": (
                ("Mbankomo", "N3", "Mvan", "Nsam", "Mvog-Mbi", "Poste centrale"),
                ("Mbankomo", "N3", "Mvan", "Carrefour Coron", "Mvog-Mbi", "Poste centrale"),
                ("Mbankomo", "N3", "Mvan", "Brasseries", "Coron", "Mvog-Mbi", "Poste centrale"),
            ),
        }
        for origin, options in routes.items():
            outbound = Ligne.objects.get(nom=f"{origin} - Poste central", active=True)
            returning = Ligne.objects.get(nom=f"Poste central - {origin}", active=True)
            expected_count = 2 if origin == "Nomayos" else 1
            self.assertEqual(outbound.variantes.filter(active=True).count(), expected_count)
            self.assertEqual(returning.variantes.filter(active=True).count(), expected_count)
            for number, stops in enumerate(options, start=1):
                with self.subTest(origin=origin, option=number):
                    forward = Variante.objects.get(ligne=outbound, nom=f"Option {number}")
                    reverse_route = Variante.objects.get(ligne=returning, nom=f"Option {number}")
                    self.assertEqual(
                        list(forward.etapes.order_by("ordre").values_list("nom", flat=True)),
                        list(stops),
                    )
                    self.assertEqual(
                        list(reverse_route.etapes.order_by("ordre").values_list("nom", flat=True)),
                        list(reversed(stops)),
                    )
                    self.assertIsNone(forward.distance_totale)
                    self.assertIsNone(forward.etapes.first().distance_depuis_precedente)


class VarianteOrderingFormTest(TestCase):
    def test_admin_form_saves_steps_in_the_entered_order(self):
        line = Ligne.objects.create(nom="Alpha - Beta")
        form = VarianteForm(
            {
                "ligne": line.pk,
                "nom": "Parcours avec détour",
                "distance_totale": "",
                "duree_estimee_minutes": "",
                "statut_verification": Variante.StatutVerification.A_VERIFIER,
                "source_reference": "À vérifier sur la carte.",
                "active": "on",
                "etapes_ordonnees": "Alpha\nCarrefour Est\nCarrefour Ouest\nBeta",
            }
        )

        self.assertTrue(form.is_valid(), form.errors)
        variante = form.save()
        self.assertEqual(
            [etape.nom for etape in variante.etapes_ordonnees],
            ["Alpha", "Carrefour Est", "Carrefour Ouest", "Beta"],
        )

    def test_administration_page_creates_a_variant_with_its_steps(self):
        administrateur = Utilisateur.objects.create_user(
            username="admin-ordered-route",
            password="Test-123456!",
            role=Utilisateur.Role.ADMINISTRATEUR,
        )
        self.client.force_login(administrateur)
        line = Ligne.objects.create(nom="Source - Destination")

        response = self.client.post(
            reverse("admin_parametres", args=["variantes"]),
            {
                "ligne": line.pk,
                "nom": "Parcours administrable",
                "distance_totale": "",
                "duree_estimee_minutes": "",
                "statut_verification": Variante.StatutVerification.A_VERIFIER,
                "source_reference": "Source à confirmer.",
                "active": "on",
                "etapes_ordonnees": "Source\nArrêt intermédiaire\nDestination",
            },
        )

        self.assertEqual(response.status_code, 302)
        variante = Variante.objects.get(ligne=line, nom="Parcours administrable")
        self.assertEqual(
            [etape.nom for etape in variante.etapes_ordonnees],
            ["Source", "Arrêt intermédiaire", "Destination"],
        )


class AvailabilitySchedulingTest(TestCase):
    def setUp(self):
        self.ligne = Ligne.objects.create(nom="Ligne horaire configurable")
        initialiser_horaires_ligne(self.ligne)
        self.date_future = timezone.localdate() + timedelta(days=2)

    def _aware(self, day, hour, minute=0):
        return timezone.make_aware(
            datetime.combine(day, time(hour, minute)),
            timezone.get_current_timezone(),
        )

    def test_nouvelle_ligne_recoit_les_tranches_generales(self):
        self.assertEqual(RegleHoraire.objects.filter(ligne=self.ligne).count(), 35)
        tranche = RegleHoraire.objects.get(
            ligne=self.ligne,
            jour_semaine=0,
            heure_premier_depart=time(8, 0),
        )
        self.assertEqual(tranche.heure_fermeture, time(10, 0))
        self.assertEqual(tranche.intervalle_minutes, 60)
        self.assertIsNone(tranche.duree_estimee_minutes)

    def test_proposition_automatisee_applique_le_delai_et_l_arrondi(self):
        declaration = self._aware(self.date_future, 9, 20)
        depart = proposer_depart(self.ligne, declaration)
        self.assertEqual(timezone.localtime(depart).date(), self.date_future)
        self.assertEqual(timezone.localtime(depart).time(), time(11, 0))

        declaration = self._aware(self.date_future, 10, 30)
        depart = proposer_depart(self.ligne, declaration)
        self.assertEqual(timezone.localtime(depart).time(), time(12, 0))

    def test_declaration_apres_18_ou_avant_08_propose_un_depart_du_service(self):
        declaration_soir = self._aware(self.date_future, 19, 0)
        depart_soir = timezone.localtime(proposer_depart(self.ligne, declaration_soir))
        self.assertEqual(depart_soir.date(), self.date_future + timedelta(days=1))
        self.assertEqual(depart_soir.time(), time(8, 0))

        declaration_matin = self._aware(self.date_future, 6, 0)
        depart_matin = timezone.localtime(proposer_depart(self.ligne, declaration_matin))
        self.assertEqual(depart_matin.date(), self.date_future)
        self.assertEqual(depart_matin.time(), time(8, 0))

    def test_programmation_manuelle_ne_contourne_pas_le_delai_ni_les_creneaux(self):
        declaration = self._aware(self.date_future, 9, 20)
        with self.assertRaises(ValidationError):
            valider_depart_programme(self.ligne, self._aware(self.date_future, 10, 0), declaration)
        with self.assertRaises(ValidationError):
            valider_depart_programme(self.ligne, self._aware(self.date_future, 10, 30), declaration)
        rule = valider_depart_programme(
            self.ligne,
            self._aware(self.date_future, 11, 0),
            declaration,
        )
        self.assertEqual(rule.heure_ouverture, time(10, 0))

    def test_administrateur_cree_un_trajet_et_les_regles_generales_sont_ajoutees(self):
        administrateur = Utilisateur.objects.create_user(
            username="admin-line",
            password="Test-123456!",
            role=Utilisateur.Role.ADMINISTRATEUR,
        )
        self.client.force_login(administrateur)
        response = self.client.get(reverse("admin_parametres", args=["lignes"]))
        self.assertEqual(response.context["form"]["duree_estimee_minutes"].value(), 90)
        self.assertEqual(response.context["form"]["duree_embarquement_minutes"].value(), 15)
        response = self.client.post(
            reverse("admin_parametres", args=["lignes"]),
            {
                "nom": "Nouvel axe administrable",
                "description": "Itinéraire créé depuis l'administration.",
                "duree_estimee_minutes": 75,
                "duree_embarquement_minutes": 12,
                "active": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        ligne = Ligne.objects.get(nom="Nouvel axe administrable")
        self.assertEqual(ligne.duree_estimee_minutes, 75)
        self.assertEqual(ligne.duree_embarquement_minutes, 12)
        self.assertEqual(RegleHoraire.objects.filter(ligne=ligne).count(), 35)
        self.assertEqual(Tarif.objects.filter(ligne=ligne, actif=True).count(), 4)

    def test_formulaire_tarif_affiche_le_prix_indicatif(self):
        administrateur = Utilisateur.objects.create_user(
            username="admin-tariff",
            password="Test-123456!",
            role=Utilisateur.Role.ADMINISTRATEUR,
        )
        self.client.force_login(administrateur)
        response = self.client.get(reverse("admin_parametres", args=["tarifs"]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["form"]["prix"].value(), Decimal("1000.00"))

    def test_corridors_existants_ont_des_durees_et_tarifs_indicatifs_par_defaut(self):
        leboudi = Ligne.objects.get(nom="Leboudi - Poste central")
        soa = Ligne.objects.get(nom="Soa - Poste central")
        self.assertEqual((leboudi.duree_estimee_minutes, leboudi.duree_embarquement_minutes), (120, 15))
        self.assertEqual((soa.duree_estimee_minutes, soa.duree_embarquement_minutes), (90, 15))
        self.assertEqual(
            dict(Tarif.objects.filter(ligne=soa).values_list("categorie__nom", "prix")),
            {
                "ECO": Decimal("1000.00"),
                "CONFORT": Decimal("1500.00"),
                "CONFORT PLUS": Decimal("2000.00"),
                "PRESTIGE": Decimal("2500.00"),
            },
        )

    def test_initialisation_tarifs_cree_les_manquants_sans_ecraser_les_prix_personnalises(self):
        ligne = Ligne.objects.create(nom="Ligne tarif personnalisable")
        self.assertEqual((ligne.duree_estimee_minutes, ligne.duree_embarquement_minutes), (90, 15))
        categorie = Categorie.objects.get(nom=Categorie.Nom.ECO)
        Tarif.objects.create(ligne=ligne, categorie=categorie, prix=Decimal("2350.00"))

        nombre_cree = initialiser_tarifs_ligne(ligne)

        self.assertEqual(nombre_cree, 3)
        self.assertEqual(
            Tarif.objects.get(ligne=ligne, categorie=categorie).prix,
            Decimal("2350.00"),
        )
        self.assertEqual(Tarif.objects.filter(ligne=ligne).count(), 4)


class RouteRegroupingMigrationTest(TestCase):
    def setUp(self):
        self.conducteur = Utilisateur.objects.create_user(
            username="driver-route-migration",
            password="Test-123456!",
            role=Utilisateur.Role.CONDUCTEUR,
        )
        self.categorie, _ = Categorie.objects.get_or_create(
            nom=Categorie.Nom.ECO,
            defaults={"seuil_minimum": 0},
        )
        self.vehicule = Vehicule.objects.create(
            conducteur=self.conducteur,
            marque="Toyota",
            modele="Yaris",
            couleur="Blanche",
            immatriculation="MIGRATION-01",
            capacite_max=3,
            categorie=self.categorie,
            statut=Vehicule.Etat.VERIFIER,
        )
        self.depart = timezone.now() + timedelta(days=1)
        self.migration = import_module(
            "trajets.migrations.0006_alter_etape_options_alter_etape_unique_together_and_more"
        )

    def test_regrouping_moves_related_records_and_keeps_old_line(self):
        direction = Ligne.objects.get(nom="Leboudi - Poste central")
        Tarif.objects.filter(ligne=direction).delete()
        source_line = Ligne.objects.create(
            nom="Leboudi - Poste central - Option 2",
            description="Ancienne ligne d'option",
        )
        source_variant = Variante.objects.create(
            ligne=source_line,
            nom="Option 2",
            distance_totale=Decimal("15"),
        )
        step = source_line.etapes.create(
            nom="Arrêt de test",
            ordre=0,
            distance_depuis_precedente=0,
            distance_totale=0,
        )
        source_variant.etapes.add(step)
        tariff = Tarif.objects.create(
            ligne=source_line,
            categorie=self.categorie,
            prix=1000,
        )
        rule = RegleHoraire.objects.create(
            ligne=source_line,
            jour_semaine=self.depart.weekday(),
            heure_ouverture=time(7, 0),
            heure_fermeture=time(18, 0),
            heure_premier_depart=time(19, 0),
        )
        availability = Disponibilite.objects.create(
            conducteur=self.conducteur,
            ligne=source_line,
            vehicule=self.vehicule,
            depart_prevu=self.depart + timedelta(days=2),
        )
        trip = Trajet.objects.create(
            conducteur=self.conducteur,
            vehicule=self.vehicule,
            ligne=source_line,
            variante=source_variant,
            depart_prevu=self.depart + timedelta(days=2),
            echeance=self.depart + timedelta(days=2, minutes=45),
            places_disponibles=self.vehicule.capacite_max,
        )
        self.migration.regroup_route_options(apps, SimpleNamespace(connection=connection))

        direction = Ligne.objects.get(nom="Leboudi - Poste central")
        source_line.refresh_from_db()
        source_variant.refresh_from_db()
        step.refresh_from_db()
        tariff.refresh_from_db()
        rule.refresh_from_db()
        availability.refresh_from_db()
        trip.refresh_from_db()
        self.assertFalse(source_line.active)
        self.assertEqual(source_variant.ligne_id, direction.id)
        self.assertEqual(step.ligne_id, direction.id)
        self.assertEqual(tariff.ligne_id, direction.id)
        self.assertEqual(rule.ligne_id, direction.id)
        self.assertEqual(availability.ligne_id, direction.id)
        self.assertEqual(trip.ligne_id, direction.id)
        self.assertEqual(trip.variante_id, source_variant.id)

    def test_regrouping_refuses_to_overwrite_a_conflicting_tariff(self):
        direction = Ligne.objects.get(nom="Leboudi - Poste central")
        Tarif.objects.filter(ligne=direction).delete()
        source_line = Ligne.objects.create(nom="Leboudi - Poste central - Option 2")
        Tarif.objects.create(ligne=direction, categorie=self.categorie, prix=1000)
        source_tariff = Tarif.objects.create(
            ligne=source_line,
            categorie=self.categorie,
            prix=1500,
        )

        with self.assertRaises(RuntimeError):
            self.migration.regroup_route_options(
                apps,
                SimpleNamespace(connection=connection),
            )

        source_tariff.refresh_from_db()
        self.assertEqual(source_tariff.ligne_id, source_line.id)
