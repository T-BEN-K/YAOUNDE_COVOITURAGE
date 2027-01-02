from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import Disponibilite, Trajet, Variante


def premier_creneau_admissible(maintenant=None):
    maintenant = maintenant or timezone.now()
    local = timezone.localtime(maintenant)
    minimum = local + timedelta(minutes=90)
    if minimum.minute or minimum.second or minimum.microsecond:
        minimum = minimum.replace(minute=0, second=0, microsecond=0)
        minimum += timedelta(hours=1)
    else:
        minimum = minimum.replace(second=0, microsecond=0)

    if minimum.hour < 8:
        minimum = minimum.replace(hour=8)
    elif minimum.hour > 18:
        minimum = (minimum + timedelta(days=1)).replace(
            hour=8,
            minute=0,
            second=0,
            microsecond=0,
        )
    return minimum


@transaction.atomic
def creer_trajet_depuis_disponibilite(disponibilite):
    from vehicules.models import Vehicule

    conducteur = type(disponibilite.conducteur).objects.select_for_update().get(
        pk=disponibilite.conducteur_id,
    )
    vehicule = Vehicule.objects.select_for_update().get(
        pk=disponibilite.vehicule_id,
    )
    variante = Variante.objects.select_for_update().get(
        pk=disponibilite.variante_id,
    )
    if vehicule.conducteur_id != conducteur.pk:
        raise ValueError("Le véhicule sélectionné ne vous appartient pas.")
    if variante.ligne_id != disponibilite.ligne_id or not variante.active:
        raise ValueError("La variante ne correspond pas à la ligne active.")
    if not disponibilite.ligne.active:
        raise ValueError("La ligne sélectionnée n'est plus active.")
    if variante.tarif is None or variante.duree_estimee_minutes is None:
        raise ValueError("Le tarif et la durée doivent être configurés.")
    if vehicule.categorie is None:
        raise ValueError("Complétez les critères du véhicule avant sa disponibilité.")

    debut = disponibilite.depart_prevu
    debut_local = timezone.localtime(debut)
    if (
        debut_local.minute
        or debut_local.second
        or debut_local.microsecond
        or not 8 <= debut_local.hour <= 18
        or debut < premier_creneau_admissible()
    ):
        raise ValueError(
            "Le départ doit respecter les créneaux horaires et le délai minimal de 1 h 30."
        )
    fin = debut + timedelta(minutes=variante.duree_estimee_minutes)
    disponibilites_actives = (
        Disponibilite.objects.select_for_update()
        .filter(active=True)
        .filter(Q(conducteur=conducteur) | Q(vehicule=vehicule))
    )
    for existante in disponibilites_actives:
        duree_existante = (
            existante.variante.duree_estimee_minutes
            if existante.variante_id
            else None
        )
        if duree_existante is not None:
            fin_existante = existante.depart_prevu + timedelta(
                minutes=duree_existante,
            )
        else:
            trajet_existant = Trajet.objects.filter(
                conducteur=existante.conducteur,
                vehicule=existante.vehicule,
                ligne=existante.ligne,
                depart_prevu=existante.depart_prevu,
            ).first()
            fin_existante = (
                trajet_existant.echeance
                if trajet_existant
                else existante.depart_prevu + timedelta(days=1)
            )
        if debut < fin_existante and existante.depart_prevu < fin:
            raise ValueError(
                "Le conducteur ou le véhicule a déjà une disponibilité qui chevauche ce trajet."
            )

    disponibilite.conducteur = conducteur
    disponibilite.vehicule = vehicule
    disponibilite.variante = variante
    disponibilite.cree_le = timezone.now()
    try:
        disponibilite.full_clean()
    except ValidationError as error:
        raise ValueError(str(error)) from error
    disponibilite.save()
    trajet = Trajet.objects.create(
        conducteur=conducteur,
        vehicule=vehicule,
        ligne=disponibilite.ligne,
        variante=variante,
        sens=variante.sens,
        depart_prevu=debut,
        echeance=fin,
        places_disponibles=vehicule.capacite_max,
        prix=variante.tarif,
    )
    return disponibilite, trajet


@transaction.atomic
def demarrer_trajet(trajet, conducteur):
    from reservations.models import Reservation

    trajet = Trajet.objects.select_for_update().get(pk=trajet.pk)
    if trajet.conducteur_id != conducteur.pk:
        raise ValueError("Seul le conducteur du trajet peut le démarrer.")
    if trajet.statut not in {Trajet.Statut.OUVERT, Trajet.Statut.COMPLET}:
        raise ValueError("Ce trajet ne peut pas être démarré dans son état actuel.")
    maintenant = timezone.now()
    if trajet.depart_prevu > maintenant:
        raise ValueError("Le départ prévu n'est pas encore atteint.")
    if trajet.echeance <= maintenant:
        raise ValueError("L'échéance du trajet est déjà dépassée.")

    reservations_presentes = Reservation.objects.select_for_update().filter(
        trajet=trajet,
        prise_en_charge=True,
        statut__in=[
            Reservation.Statut.ATTRIBUEE,
            Reservation.Statut.CONFIRMEE,
        ],
    )
    if not reservations_presentes.exists():
        raise ValueError(
            "Un passager doit confirmer sa présence et le conducteur sa prise en charge avant le départ."
        )

    trajet.statut = Trajet.Statut.EN_COURS
    trajet.commence_le = maintenant
    trajet.save(update_fields=["statut", "commence_le"])
    reservations_presentes.update(statut=Reservation.Statut.EN_COURS)
    return trajet


def etapes_du_trajet(trajet):
    liaisons = trajet.variante.liaisons_etapes.select_related("etape").order_by(
        "ordre",
    )
    return [liaison.etape.nom for liaison in liaisons]


def itineraire_snapshot(trajet):
    return {
        "ligne": trajet.ligne.nom,
        "variante": trajet.variante.nom,
        "sens": trajet.sens,
        "etapes": etapes_du_trajet(trajet),
        "distance_km": (
            str(trajet.variante.distance_totale)
            if trajet.variante.distance_totale is not None
            else None
        ),
        "duree_estimee_minutes": trajet.variante.duree_estimee_minutes,
        "prix": str(trajet.obtenir_prix()) if trajet.obtenir_prix() is not None else None,
        "vehicule": {
            "marque": trajet.vehicule.marque,
            "modele": trajet.vehicule.modele,
            "immatriculation": trajet.vehicule.immatriculation,
        },
        "conducteur": trajet.conducteur.get_full_name() or trajet.conducteur.username,
    }


def trajet_est_echu(trajet):
    return trajet.echeance <= timezone.now()
