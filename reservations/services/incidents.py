from django.core.exceptions import PermissionDenied, ValidationError

from reservations.models import Incident, Reservation


def signaler_incident(auteur, reservation, *, type_incident, motif, explication):
    if type_incident not in dict(Incident.Type.choices):
        raise ValidationError("Type d'incident invalide.")
    if not (
        reservation.passager_id == auteur.pk
        or reservation.trajet.conducteur_id == auteur.pk
    ):
        raise PermissionDenied("Vous ne pouvez signaler un incident que sur un trajet auquel vous participez.")
    return Incident.objects.create(
        auteur=auteur,
        reservation=reservation,
        trajet=reservation.trajet,
        type=type_incident,
        motif=motif,
        explication=explication,
    )


def changer_etat_incident(incident, etat):
    if etat not in dict(Incident.Etat.choices):
        raise ValidationError("État d'incident invalide.")
    incident.etat = etat
    incident.save(update_fields=["etat"])
    return incident
