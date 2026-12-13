from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from reservations.models import Paiement, Reservation


@transaction.atomic
def confirmer_paiement(reservation_id, utilisateur):
    reservation = (
        Reservation.objects.select_for_update()
        .select_related("trajet")
        .filter(pk=reservation_id)
        .first()
    )
    if reservation is None:
        raise Reservation.DoesNotExist
    if utilisateur.pk not in [reservation.passager_id, reservation.trajet.conducteur_id]:
        raise PermissionDenied("Vous ne pouvez pas confirmer ce paiement.")
    if reservation.statut == Reservation.Statut.ANNULEE:
        raise PermissionDenied("Une réservation annulée ne peut pas faire l'objet d'un paiement.")

    if utilisateur.pk == reservation.passager_id:
        reservation.confirmation_paiement_passager = True
        confirmation_fields = ["confirmation_paiement_passager"]
    else:
        reservation.confirmation_paiement_conducteur = True
        confirmation_fields = ["confirmation_paiement_conducteur"]
    reservation.save(update_fields=confirmation_fields)

    if not (
        reservation.confirmation_paiement_passager
        and reservation.confirmation_paiement_conducteur
    ):
        return None

    paiement = Paiement.objects.filter(reservation=reservation).first()
    if paiement is None:
        paiement = Paiement.objects.create(
            reservation=reservation,
            conducteur=reservation.trajet.conducteur,
            passager=reservation.passager,
            montant=reservation.prix,
            confirmation_conducteur=True,
            confirmation_passager=True,
            confirme_le=timezone.now(),
        )
    elif paiement.confirme_le is None:
        paiement.confirmation_passager = True
        paiement.confirmation_conducteur = True
        paiement.confirme_le = timezone.now()
        paiement.save(
            update_fields=[
                "confirmation_passager",
                "confirmation_conducteur",
                "confirme_le",
            ]
        )
    return paiement
