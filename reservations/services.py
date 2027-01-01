from django.db import transaction
from django.utils import timezone
from trajets.services import itineraire_snapshot
from .models import Reservation


@transaction.atomic
def creer_reservation(passager, trajet, nombre_places=1):
    if not passager.est_passager():
        raise ValueError("Seul un passager peut réserver.")
    if nombre_places < 1:
        raise ValueError("Le nombre de places doit être supérieur à zéro.")
    if Reservation.objects.filter(
        passager=passager,
        statut__in=["ATTRIBUEE", "CONFIRMEE", "EN_COURS"],
    ).exists():
        raise ValueError("Vous avez déjà une réservation active.")

    trajet_verrouille = type(trajet).objects.select_for_update().get(pk=trajet.pk)
    if trajet_verrouille.statut != trajet_verrouille.Statut.OUVERT:
        raise ValueError("Ce trajet n'est plus ouvert.")
    if trajet_verrouille.depart_prevu <= timezone.now():
        raise ValueError("Ce trajet a déjà commencé ou est passé.")
    if nombre_places > trajet_verrouille.places_disponibles:
        raise ValueError("Il ne reste pas assez de places.")

    prix_unitaire = trajet_verrouille.obtenir_prix()
    if prix_unitaire is None:
        raise ValueError("Aucun tarif n'est configuré pour ce trajet.")

    ordre = (
        Reservation.objects.filter(trajet=trajet_verrouille).count() + 1
    )
    reservation = Reservation.objects.create(
        trajet=trajet_verrouille,
        passager=passager,
        ordre_arrivee=ordre,
        nombre_places=nombre_places,
        itineraire_snapshot=itineraire_snapshot(trajet_verrouille),
        prix=prix_unitaire * nombre_places,
    )
    trajet_verrouille.places_disponibles -= nombre_places
    if trajet_verrouille.places_disponibles == 0:
        trajet_verrouille.statut = trajet_verrouille.Statut.COMPLET
    trajet_verrouille.save(update_fields=["places_disponibles", "statut"])
    return reservation


def confirmer_prise_en_charge(reservation, acteur):
    if acteur == reservation.passager:
        reservation.confirmation_passager = True
    elif acteur == reservation.trajet.conducteur:
        reservation.confirmation_conducteur = True
    else:
        raise ValueError("Vous ne participez pas à cette réservation.")
    reservation.prise_en_charge = (
        reservation.confirmation_passager and reservation.confirmation_conducteur
    )
    reservation.save(update_fields=[
        "confirmation_passager",
        "confirmation_conducteur",
        "prise_en_charge",
    ])
    return reservation


def cloturer_trajets_echus():
    from django.utils import timezone
    from trajets.models import Trajet

    trajets = Trajet.objects.filter(
        echeance__lte=timezone.now(),
    ).exclude(statut=Trajet.Statut.TERMINE)
    count = 0
    for trajet in trajets:
        trajet.statut = Trajet.Statut.TERMINE
        trajet.save(update_fields=["statut"])
        Reservation.objects.filter(trajet=trajet).exclude(
            statut=Reservation.Statut.ANNULEE,
        ).update(statut=Reservation.Statut.TERMINEE)
        count += 1
    return count
