from datetime import timedelta

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from reservations.models import Reservation
from trajets.models import Disponibilite, Trajet


@transaction.atomic
def confirmer_prise_en_charge(reservation_id, utilisateur, acteur):
    reservation = (
        Reservation.objects.select_for_update()
        .select_related("trajet")
        .filter(pk=reservation_id)
        .first()
    )
    if reservation is None:
        raise Reservation.DoesNotExist
    maintenant = timezone.now()
    if reservation.statut not in [Reservation.Statut.ATTRIBUEE, Reservation.Statut.CONFIRMEE]:
        raise PermissionDenied("Cette réservation n'est pas dans une phase de prise en charge.")
    if reservation.trajet.statut in [Trajet.Statut.TERMINE, Trajet.Statut.ANNULE]:
        raise PermissionDenied("Ce trajet est déjà clôturé.")
    if reservation.trajet.statut == Trajet.Statut.EN_COURS:
        raise PermissionDenied("Le trajet a déjà commencé.")
    ouverture_embarquement = reservation.trajet.depart_prevu - timedelta(
        minutes=settings.PICKUP_CONFIRMATION_BEFORE_MINUTES
    )
    if maintenant < ouverture_embarquement:
        raise PermissionDenied("La prise en charge sera disponible peu avant le départ.")
    if maintenant > reservation.trajet.echeance:
        raise PermissionDenied("L'échéance du trajet est dépassée.")

    if acteur == "passager" and reservation.passager_id == utilisateur.id:
        if not reservation.confirmation_passager:
            reservation.confirmation_passager = True
            reservation.confirmation_passager_le = maintenant
    elif acteur == "conducteur" and reservation.trajet.conducteur_id == utilisateur.id:
        if not reservation.confirmation_conducteur:
            reservation.confirmation_conducteur = True
            reservation.confirmation_conducteur_le = maintenant
    else:
        raise PermissionDenied("Vous ne pouvez pas confirmer cette réservation.")

    reservation.prise_en_charge = reservation.confirmation_passager and reservation.confirmation_conducteur
    if reservation.prise_en_charge:
        reservation.prise_en_charge_le = reservation.prise_en_charge_le or maintenant
        reservation.statut = Reservation.Statut.EN_COURS
        reservation.trajet.statut = Trajet.Statut.EN_COURS
        reservation.trajet.save(update_fields=["statut"])
    else:
        reservation.statut = Reservation.Statut.CONFIRMEE
    reservation.save()
    return reservation


@transaction.atomic
def terminer_reservation(reservation_id, passager):
    reservation = (
        Reservation.objects.select_for_update()
        .select_related("trajet")
        .filter(pk=reservation_id, passager=passager)
        .first()
    )
    if reservation is None:
        raise PermissionDenied("Cette réservation ne vous appartient pas.")
    if reservation.statut != Reservation.Statut.EN_COURS:
        raise PermissionDenied("Le trajet doit être en cours avant de pouvoir être terminé.")

    maintenant = timezone.now()
    reservation.fin_passager = True
    reservation.fin_passager_le = reservation.fin_passager_le or maintenant
    reservation.statut = Reservation.Statut.TERMINEE
    reservation.save()
    _terminer_trajet_si_reservations_terminees(reservation.trajet)
    return reservation


def _terminer_trajet_si_reservations_terminees(trajet):
    reservations_actives = trajet.reservations.exclude(
        statut__in=[Reservation.Statut.TERMINEE, Reservation.Statut.ANNULEE]
    )
    if not reservations_actives.exists():
        trajet.statut = Trajet.Statut.TERMINE
        trajet.save(update_fields=["statut"])
        _desactiver_disponibilite(trajet)


def _desactiver_disponibilite(trajet):
    Disponibilite.objects.filter(
        conducteur=trajet.conducteur,
        ligne=trajet.ligne,
        vehicule=trajet.vehicule,
        depart_prevu=trajet.depart_prevu,
    ).update(active=False)


@transaction.atomic
def cloturer_trajet_si_echu(trajet, maintenant=None):
    maintenant = maintenant or timezone.now()
    trajet = Trajet.objects.select_for_update().get(pk=trajet.pk)
    return _cloturer_trajet_expire(trajet, maintenant)


def _cloturer_trajet_expire(trajet, maintenant):
    if trajet.statut in [Trajet.Statut.TERMINE, Trajet.Statut.ANNULE] or maintenant < trajet.echeance:
        return False

    reservations = list(trajet.reservations.select_for_update().order_by("pk"))
    trajet_termine = False
    for reservation in reservations:
        if reservation.statut in [Reservation.Statut.ATTRIBUEE, Reservation.Statut.CONFIRMEE]:
            reservation.statut = Reservation.Statut.ANNULEE
            reservation.save(update_fields=["statut"])
        elif reservation.statut == Reservation.Statut.EN_COURS:
            reservation.statut = Reservation.Statut.TERMINEE
            reservation.fin_passager_le = maintenant
            reservation.save(update_fields=["statut", "fin_passager_le"])
            trajet_termine = True
        elif reservation.statut == Reservation.Statut.TERMINEE:
            trajet_termine = True

    if any(
        reservation.statut not in [Reservation.Statut.TERMINEE, Reservation.Statut.ANNULEE]
        for reservation in reservations
    ):
        return False

    trajet.statut = Trajet.Statut.TERMINE if trajet_termine else Trajet.Statut.ANNULE
    trajet.save(update_fields=["statut"])
    _desactiver_disponibilite(trajet)
    return True


@transaction.atomic
def cloturer_echeances(maintenant=None):
    maintenant = maintenant or timezone.now()
    trajets = Trajet.objects.select_for_update().exclude(
        statut__in=[Trajet.Statut.TERMINE, Trajet.Statut.ANNULE]
    ).filter(echeance__lte=maintenant)
    nombre_trajets_clotures = 0
    for trajet in trajets:
        if _cloturer_trajet_expire(trajet, maintenant):
            nombre_trajets_clotures += 1
    return nombre_trajets_clotures
