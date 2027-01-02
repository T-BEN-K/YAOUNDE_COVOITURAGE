from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from trajets.services import itineraire_snapshot
from .models import Paiement, Reservation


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


@transaction.atomic
def annuler_reservation(reservation):
    from trajets.models import Trajet

    trajet = Trajet.objects.select_for_update().get(pk=reservation.trajet_id)
    reservation_verrouillee = Reservation.objects.select_for_update().get(
        pk=reservation.pk,
    )
    if reservation_verrouillee.statut not in {
        Reservation.Statut.ATTRIBUEE,
        Reservation.Statut.CONFIRMEE,
    }:
        raise ValueError("Cette réservation ne peut plus être annulée.")
    if (
        trajet.statut not in {Trajet.Statut.OUVERT, Trajet.Statut.COMPLET}
        or trajet.depart_prevu <= timezone.now()
        or reservation_verrouillee.prise_en_charge
    ):
        raise ValueError("Ce trajet a commencé ou la prise en charge est confirmée.")
    if Paiement.objects.filter(
        reservation=reservation_verrouillee,
        confirme_le__isnull=False,
    ).exists():
        raise ValueError(
            "Un paiement confirmé doit être traité avant l'annulation."
        )

    nouvelles_places = (
        trajet.places_disponibles + reservation_verrouillee.nombre_places
    )
    if nouvelles_places > trajet.vehicule.capacite_max:
        raise ValueError(
            "La capacité du trajet est incohérente; les places n'ont pas été modifiées."
        )

    reservation_verrouillee.statut = Reservation.Statut.ANNULEE
    reservation_verrouillee.save(update_fields=["statut"])
    trajet.places_disponibles = nouvelles_places
    if trajet.statut == Trajet.Statut.COMPLET:
        trajet.statut = Trajet.Statut.OUVERT
    trajet.save(update_fields=["places_disponibles", "statut"])
    return reservation_verrouillee


@transaction.atomic
def confirmer_prise_en_charge(reservation, acteur):
    from trajets.models import Trajet

    trajet = Trajet.objects.select_for_update().get(pk=reservation.trajet_id)
    reservation = Reservation.objects.select_for_update().get(pk=reservation.pk)
    if acteur.pk == reservation.passager_id:
        acteur_confirmation = "confirmation_passager"
        horodatage = "confirmation_passager_le"
    elif acteur.pk == trajet.conducteur_id:
        acteur_confirmation = "confirmation_conducteur"
        horodatage = "confirmation_conducteur_le"
    else:
        raise ValueError("Vous ne participez pas à cette réservation.")
    if reservation.statut not in {
        Reservation.Statut.ATTRIBUEE,
        Reservation.Statut.CONFIRMEE,
    } or trajet.statut not in {
        Trajet.Statut.OUVERT,
        Trajet.Statut.COMPLET,
    }:
        raise ValueError("La prise en charge n'est pas possible dans cet état.")

    maintenant = timezone.now()
    if not getattr(reservation, acteur_confirmation):
        setattr(reservation, acteur_confirmation, True)
        setattr(reservation, horodatage, maintenant)
    reservation.prise_en_charge = (
        reservation.confirmation_passager
        and reservation.confirmation_conducteur
    )
    fields = [
        acteur_confirmation,
        horodatage,
        "prise_en_charge",
    ]
    if (
        reservation.prise_en_charge
        and reservation.statut == Reservation.Statut.ATTRIBUEE
    ):
        reservation.statut = Reservation.Statut.CONFIRMEE
        fields.append("statut")
    reservation.save(update_fields=fields)
    return reservation


@transaction.atomic
def cloturer_trajets_echus():
    from django.utils import timezone
    from trajets.models import Disponibilite, Trajet

    maintenant = timezone.now()
    trajets = (
        Trajet.objects.select_for_update()
        .filter(
            Q(echeance__lte=maintenant)
            | Q(
                depart_prevu__lte=maintenant,
                statut__in=[Trajet.Statut.OUVERT, Trajet.Statut.COMPLET],
            ),
        )
        .exclude(statut__in=[Trajet.Statut.TERMINE, Trajet.Statut.ANNULE])
    )
    count = 0
    for trajet in trajets:
        reservations_actives = Reservation.objects.filter(trajet=trajet).exclude(
            statut=Reservation.Statut.ANNULEE,
        )
        prise_en_charge_confirmee = reservations_actives.filter(
            prise_en_charge=True,
        )
        if (
            trajet.echeance <= maintenant
            and trajet.statut == Trajet.Statut.EN_COURS
            and prise_en_charge_confirmee.exists()
        ):
            trajet.statut = Trajet.Statut.TERMINE
            prise_en_charge_confirmee.update(statut=Reservation.Statut.TERMINEE)
            reservations_actives.exclude(
                pk__in=prise_en_charge_confirmee.values("pk"),
            ).update(statut=Reservation.Statut.ANNULEE)
        elif not reservations_actives.exists():
            trajet.statut = Trajet.Statut.ANNULE
        elif trajet.echeance <= maintenant:
            trajet.statut = Trajet.Statut.ANNULE
            reservations_actives.update(statut=Reservation.Statut.ANNULEE)
        else:
            continue
        if trajet.statut == Trajet.Statut.TERMINE:
            trajet.termine_le = maintenant
            trajet.save(update_fields=["statut", "termine_le"])
        else:
            trajet.save(update_fields=["statut"])
        Disponibilite.objects.filter(
            conducteur=trajet.conducteur,
            vehicule=trajet.vehicule,
            ligne=trajet.ligne,
            variante=trajet.variante,
            depart_prevu=trajet.depart_prevu,
            active=True,
        ).update(active=False)
        count += 1
    return count
