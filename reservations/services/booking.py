from django.db import transaction
from django.db.models import F, IntegerField, OuterRef, Subquery, Sum, Value
from django.db.models.functions import Coalesce, Greatest, Least
from django.utils import timezone

from gestion.services.configuration import lire_heure
from reservations.models import DemandeTrajet, Reservation
from reservations.services.itinerary import creer_instantane_itineraire
from trajets.models import Trajet
from utilisateurs.models import Utilisateur


class ReservationRefusee(Exception):
    pass


def obtenir_trajet_reservable(passager, trajet_id):
    if passager.role != Utilisateur.Role.PASSAGER:
        raise ReservationRefusee("Seul un passager peut réserver un trajet.")
    try:
        trajet = Trajet.objects.select_related(
            "conducteur",
            "vehicule__categorie",
            "ligne",
            "variante",
        ).get(pk=trajet_id)
    except Trajet.DoesNotExist as error:
        raise ReservationRefusee("Ce trajet n'existe plus.") from error
    _verifier_reservabilite(passager, trajet)
    return trajet


def _verifier_reservabilite(passager, trajet):
    maintenant = timezone.now()
    depart_local = timezone.localtime(trajet.depart_prevu)
    maintenant_local = timezone.localtime(maintenant)
    if maintenant >= trajet.depart_prevu:
        raise ReservationRefusee("Les réservations sont fermées à l'heure de départ.")
    if (
        depart_local.date() == maintenant_local.date()
        and maintenant_local.time().replace(tzinfo=None) >= lire_heure("heure_fin_service")
    ):
        raise ReservationRefusee("Les réservations pour les départs du jour sont fermées.")
    if not trajet.ligne.active:
        raise ReservationRefusee("Cette ligne est désactivée.")
    if not trajet.variante.active:
        raise ReservationRefusee("Cette variante d'itinéraire est désactivée.")
    if trajet.reservations_ouvertes_le and maintenant < trajet.reservations_ouvertes_le:
        raise ReservationRefusee("Les réservations ne sont pas encore ouvertes.")
    if trajet.statut != Trajet.Statut.OUVERT:
        raise ReservationRefusee("Ce trajet n'est plus ouvert aux réservations.")
    if Reservation.objects.filter(
        passager=passager,
        statut__in=[Reservation.Statut.ATTRIBUEE, Reservation.Statut.CONFIRMEE, Reservation.Statut.EN_COURS],
    ).exists():
        raise ReservationRefusee("Vous avez déjà une réservation active.")
    if places_restantes(trajet) < 1:
        raise ReservationRefusee("Toutes les places sont déjà attribuées.")


def places_restantes(trajet):
    places_attribuees = (
        Reservation.objects.filter(trajet=trajet)
        .exclude(statut=Reservation.Statut.ANNULEE)
        .aggregate(total=Sum("nombre_places"))["total"]
        or 0
    )
    capacite = min(trajet.places_disponibles, trajet.vehicule.capacite_max)
    return max(0, capacite - places_attribuees)


def annoter_places_restantes(trajets):
    places_reservees = (
        Reservation.objects.filter(trajet_id=OuterRef("pk"))
        .exclude(statut=Reservation.Statut.ANNULEE)
        .values("trajet_id")
        .annotate(total=Sum("nombre_places"))
        .values("total")[:1]
    )
    return trajets.annotate(
        places_reservees=Coalesce(
            Subquery(places_reservees, output_field=IntegerField()),
            Value(0),
        )
    ).annotate(
        places_restantes_calc=Greatest(
            Value(0),
            Least(
                F("places_disponibles"),
                F("vehicule__capacite_max"),
            ) - F("places_reservees"),
        )
    )


@transaction.atomic
def attribuer_reservation(passager, trajet_id):
    if passager.role != Utilisateur.Role.PASSAGER:
        raise ReservationRefusee("Seul un passager peut réserver un trajet.")
    Utilisateur.objects.select_for_update().get(pk=passager.pk)
    if DemandeTrajet.objects.filter(
        passager=passager,
        statut=DemandeTrajet.Statut.EN_ATTENTE,
    ).exists():
        raise ReservationRefusee("Annulez d'abord votre demande en attente avant de choisir un autre trajet.")
    try:
        Trajet.objects.select_for_update().get(pk=trajet_id)
        trajet = Trajet.objects.select_related(
            "conducteur",
            "vehicule__categorie",
            "ligne",
            "variante",
        ).get(pk=trajet_id)
    except Trajet.DoesNotExist as error:
        raise ReservationRefusee("Ce trajet n'existe plus.") from error

    _verifier_reservabilite(passager, trajet)

    tarif = trajet.ligne.tarifs.filter(categorie=trajet.vehicule.categorie, actif=True).first()
    if not tarif:
        raise ReservationRefusee("Le tarif de cette ligne et de cette catégorie n'est pas encore configuré.")

    dernier_ordre = (
        Reservation.objects.filter(trajet=trajet)
        .order_by("-ordre_arrivee")
        .values_list("ordre_arrivee", flat=True)
        .first()
        or 0
    )
    reservation = Reservation.objects.create(
        trajet=trajet,
        passager=passager,
        ordre_arrivee=dernier_ordre + 1,
        categorie_acceptee=trajet.vehicule.categorie.nom,
        prix=tarif.prix,
        itineraire_snapshot=creer_instantane_itineraire(trajet),
    )
    if places_restantes(trajet) == 0:
        trajet.statut = Trajet.Statut.COMPLET
        trajet.save(update_fields=["statut"])
    return reservation
