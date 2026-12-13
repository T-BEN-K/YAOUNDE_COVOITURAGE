from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Avg

from reservations.models import Avis, Reservation
from vehicules.models import EvaluationVehicule


def annoter_notes_moyennes(trajets):
    return trajets.annotate(
        conducteur_note=Avg("conducteur__avis_recus__note"),
        vehicule_note=Avg("vehicule__avis__note"),
    )


@transaction.atomic
def enregistrer_evaluation(passager, reservation, *, note_conducteur, note_vehicule, commentaire_conducteur="", commentaire_vehicule=""):
    if not 1 <= note_conducteur <= 5 or not 1 <= note_vehicule <= 5:
        raise ValidationError("Les notes doivent être comprises entre 1 et 5.")
    reservation = (
        Reservation.objects.select_for_update()
        .select_related("trajet__conducteur", "trajet__vehicule")
        .filter(pk=reservation.pk)
        .first()
    )
    if reservation is None or reservation.passager_id != passager.pk:
        raise PermissionDenied("Cette réservation ne vous appartient pas.")
    if reservation.statut != Reservation.Statut.TERMINEE:
        raise PermissionDenied("Une réservation doit être terminée avant son évaluation.")
    if Avis.objects.filter(reservation=reservation).exists() or EvaluationVehicule.objects.filter(reservation=reservation).exists():
        raise PermissionDenied("Cette réservation a déjà été évaluée.")

    avis = Avis.objects.create(
        passager=passager,
        conducteur=reservation.trajet.conducteur,
        vehicule=reservation.trajet.vehicule,
        reservation=reservation,
        note=note_conducteur,
        commentaire=commentaire_conducteur,
    )
    EvaluationVehicule.objects.create(
        vehicule=reservation.trajet.vehicule,
        reservation=reservation,
        note=note_vehicule,
        commentaire=commentaire_vehicule,
    )
    return avis
