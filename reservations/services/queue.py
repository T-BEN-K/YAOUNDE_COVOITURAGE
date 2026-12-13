from datetime import datetime, timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max, Q
from django.utils import timezone

from gestion.services.configuration import lire_heure
from reservations.models import DemandeTrajet, Reservation
from reservations.services.itinerary import creer_instantane_itineraire
from trajets.models import Disponibilite, Ligne, RegleHoraire, Trajet
from trajets.services.availability import trouver_regle_horaire
from utilisateurs.models import Utilisateur

from .booking import ReservationRefusee, places_restantes


@transaction.atomic
def creer_demande_trajet(passager, ligne_id, regle_horaire_id, date_service):
    if passager.role != Utilisateur.Role.PASSAGER:
        raise ReservationRefusee("Seul un passager peut demander un trajet.")

    try:
        ligne = Ligne.objects.select_for_update().get(pk=ligne_id, active=True)
    except Ligne.DoesNotExist as error:
        raise ReservationRefusee("La ligne ou la tranche horaire n'est plus disponible.") from error
    try:
        regle = (
            RegleHoraire.objects.select_for_update().get(
                pk=regle_horaire_id,
                ligne=ligne,
                jour_semaine=date_service.weekday(),
                active=True,
            )
            if regle_horaire_id is not None
            else None
        )
    except RegleHoraire.DoesNotExist as error:
        raise ReservationRefusee("La ligne ou la tranche horaire n'est plus disponible.") from error

    Utilisateur.objects.select_for_update().get(pk=passager.pk)
    maintenant = timezone.now()
    date_locale = timezone.localdate(maintenant)
    if date_service < date_locale:
        raise ReservationRefusee("La date du trajet doit être aujourd'hui ou plus tard.")
    if (
        date_service == date_locale
        and timezone.localtime(maintenant).time().replace(tzinfo=None) >= lire_heure("heure_fin_service")
    ):
        raise ReservationRefusee("Les demandes pour les départs du jour sont fermées.")
    regles = (
        [regle]
        if regle is not None
        else list(
            RegleHoraire.objects.select_for_update().filter(
                ligne=ligne,
                jour_semaine=date_service.weekday(),
                active=True,
            )
        )
    )
    regles_avec_depart = [
        candidate
        for candidate in regles
        if _tranche_a_un_depart_futur(date_service, candidate, maintenant)
    ]
    if not regles_avec_depart:
        raise ReservationRefusee("Cette tranche n'a plus de départ disponible à cette date.")
    regles_ouvertes = [
        candidate
        for candidate in regles_avec_depart
        if maintenant
        >= timezone.make_aware(
            datetime.combine(date_service, candidate.heure_ouverture),
            timezone.get_current_timezone(),
        )
        - timedelta(minutes=candidate.ouverture_reservations_avant_minutes)
    ]
    if not regles_ouvertes:
        raise ReservationRefusee("Les demandes ne sont pas encore ouvertes pour cette tranche.")
    if Reservation.objects.filter(
        passager=passager,
        statut__in=[
            Reservation.Statut.ATTRIBUEE,
            Reservation.Statut.CONFIRMEE,
            Reservation.Statut.EN_COURS,
        ],
    ).exists():
        raise ReservationRefusee("Vous avez déjà une réservation active.")
    if DemandeTrajet.objects.filter(
        passager=passager,
        statut=DemandeTrajet.Statut.EN_ATTENTE,
    ).exists():
        raise ReservationRefusee("Vous avez déjà une demande en attente.")

    demande = DemandeTrajet.objects.create(
        passager=passager,
        ligne=ligne,
        regle_horaire=regle,
        date_service=date_service,
    )

    attribuer_demandes_disponibles(ligne, date_service, regle)
    demande.refresh_from_db()
    return demande


@transaction.atomic
def attribuer_demandes_pour_trajet(trajet):
    trajet = Trajet.objects.select_related(
        "ligne",
        "vehicule__categorie",
        "variante",
    ).get(pk=trajet.pk)
    maintenant = timezone.now()
    if (
        trajet.statut != Trajet.Statut.OUVERT
        or trajet.depart_prevu <= maintenant
        or not trajet.ligne.active
    ):
        return 0

    regle = _regle_du_trajet(trajet)
    if regle is None:
        return 0
    date_service = timezone.localtime(trajet.depart_prevu).date()
    demande_base = DemandeTrajet.objects.filter(
        ligne=trajet.ligne,
        date_service=date_service,
        statut=DemandeTrajet.Statut.EN_ATTENTE,
    ).filter(Q(regle_horaire__isnull=True) | Q(regle_horaire=regle))
    demande_ids = list(demande_base.order_by("date_demande", "pk").values_list("pk", flat=True))
    if not demande_ids:
        return 0
    passager_ids = list(
        demande_base.filter(pk__in=demande_ids)
        .order_by("passager_id")
        .values_list("passager_id", flat=True)
        .distinct()
    )
    list(
        Utilisateur.objects.select_for_update()
        .filter(pk__in=passager_ids)
        .order_by("pk")
        .values_list("pk", flat=True)
    )
    Trajet.objects.select_for_update().get(pk=trajet.pk)
    trajet = Trajet.objects.select_related("ligne", "vehicule__categorie").get(pk=trajet.pk)
    if (
        trajet.statut != Trajet.Statut.OUVERT
        or trajet.depart_prevu <= timezone.now()
        or not trajet.ligne.active
        or not trajet.variante.active
        or _regle_du_trajet(trajet) != regle
        or timezone.localtime(trajet.depart_prevu).date() != date_service
    ):
        return 0
    demandes = DemandeTrajet.objects.select_for_update().filter(
        ligne=trajet.ligne,
        date_service=date_service,
        statut=DemandeTrajet.Statut.EN_ATTENTE,
        pk__in=demande_ids,
    ).filter(
        Q(regle_horaire__isnull=True) | Q(regle_horaire=regle)
    ).select_related("passager").order_by("date_demande", "pk")
    nombre_attribue = 0

    for demande in demandes:
        if places_restantes(trajet) < 1:
            break
        if Reservation.objects.filter(
            passager=demande.passager,
            statut__in=[
                Reservation.Statut.ATTRIBUEE,
                Reservation.Statut.CONFIRMEE,
                Reservation.Statut.EN_COURS,
            ],
        ).exists():
            demande.statut = DemandeTrajet.Statut.ANNULEE
            demande.save(update_fields=["statut"])
            continue
        maintenant_locale = timezone.localtime(maintenant)
        if (
            trajet.reservations_ouvertes_le
            and maintenant < trajet.reservations_ouvertes_le
        ):
            continue
        if (
            date_service == maintenant_locale.date()
            and maintenant_locale.time().replace(tzinfo=None) >= lire_heure("heure_fin_service")
        ):
            demande.statut = DemandeTrajet.Statut.EXPIREE
            demande.save(update_fields=["statut"])
            continue

        tarif = trajet.ligne.tarifs.filter(
            categorie=trajet.vehicule.categorie,
            actif=True,
        ).first()
        if tarif is None:
            continue
        dernier_ordre = (
            Reservation.objects.filter(trajet=trajet)
            .aggregate(maximum=Max("ordre_arrivee"))["maximum"]
            or 0
        )
        reservation = Reservation.objects.create(
            trajet=trajet,
            passager=demande.passager,
            ordre_arrivee=dernier_ordre + 1,
            categorie_acceptee=trajet.vehicule.categorie.nom,
            prix=tarif.prix,
            itineraire_snapshot=creer_instantane_itineraire(trajet),
        )

        demande.statut = DemandeTrajet.Statut.ATTRIBUEE
        demande.reservation = reservation
        demande.save(update_fields=["statut", "reservation"])
        nombre_attribue += 1

    if places_restantes(trajet) == 0 and trajet.statut != Trajet.Statut.COMPLET:
        trajet.statut = Trajet.Statut.COMPLET
        trajet.save(update_fields=["statut"])
    return nombre_attribue


@transaction.atomic
def attribuer_demandes_disponibles(ligne, date_service, regle):
    trajets = (
        Trajet.objects.filter(
            ligne=ligne,
            depart_prevu__gt=timezone.now(),
            statut=Trajet.Statut.OUVERT,
            variante__active=True,
        )
        .select_related("ligne", "vehicule__categorie")
        .order_by("depart_prevu", "disponibilite__rang_file", "pk")
    )
    nombre_attribue = 0
    for trajet in trajets:
        if timezone.localtime(trajet.depart_prevu).date() != date_service:
            continue
        trajet_regle = _regle_du_trajet(trajet)
        if trajet_regle is None or (regle is not None and trajet_regle != regle):
            continue
        nombre_attribue += attribuer_demandes_pour_trajet(trajet)
    return nombre_attribue


@transaction.atomic
def annuler_demande_trajet(demande_id, passager):
    Utilisateur.objects.select_for_update().get(pk=passager.pk)
    demande = DemandeTrajet.objects.select_for_update().filter(
        pk=demande_id,
        passager=passager,
        statut=DemandeTrajet.Statut.EN_ATTENTE,
    ).first()
    if demande is None:
        raise ReservationRefusee("Cette demande en attente est introuvable.")
    demande.statut = DemandeTrajet.Statut.ANNULEE
    demande.save(update_fields=["statut"])
    return demande


@transaction.atomic
def annuler_reservation(passager, reservation_id):
    Utilisateur.objects.select_for_update().get(pk=passager.pk)
    reservation = (
        Reservation.objects.select_for_update()
        .select_related("trajet")
        .filter(pk=reservation_id, passager=passager)
        .first()
    )
    if reservation is None:
        raise ReservationRefusee("Cette réservation ne vous appartient pas.")
    if reservation.statut not in [Reservation.Statut.ATTRIBUEE, Reservation.Statut.CONFIRMEE]:
        raise ReservationRefusee("Cette réservation ne peut plus être annulée.")
    if timezone.now() >= reservation.trajet.depart_prevu:
        raise ReservationRefusee("Une réservation ne peut plus être annulée après le départ.")
    if reservation.confirmation_paiement_passager or reservation.confirmation_paiement_conducteur:
        raise ReservationRefusee("Un paiement a déjà été confirmé; contactez l'administration.")

    trajet = reservation.trajet
    reservation.statut = Reservation.Statut.ANNULEE
    reservation.save(update_fields=["statut"])
    if trajet.statut == Trajet.Statut.COMPLET and places_restantes(trajet) > 0:
        trajet.statut = Trajet.Statut.OUVERT
        trajet.save(update_fields=["statut"])
    attribuer_demandes_pour_trajet(trajet)
    return reservation


@transaction.atomic
def cloturer_demandes_expirees(maintenant=None):
    maintenant = maintenant or timezone.now()
    maintenant_locale = timezone.localtime(maintenant)
    demandes_expirees = Q(date_service__lt=maintenant_locale.date())
    heure_locale = maintenant_locale.time().replace(tzinfo=None)
    if heure_locale >= lire_heure("heure_fin_service"):
        demandes_expirees |= Q(
            date_service=maintenant_locale.date(),
            regle_horaire__isnull=True,
        ) | Q(
            date_service=maintenant_locale.date(),
            regle_horaire__heure_fermeture__lte=heure_locale,
        )
    else:
        demandes_expirees |= Q(
            date_service=maintenant_locale.date(),
            regle_horaire__heure_fermeture__lte=heure_locale,
        )
    return DemandeTrajet.objects.filter(
        statut=DemandeTrajet.Statut.EN_ATTENTE,
    ).filter(demandes_expirees).update(statut=DemandeTrajet.Statut.EXPIREE)


def _regle_du_trajet(trajet):
    disponibilite = Disponibilite.objects.filter(trajet=trajet).select_related("regle_horaire").first()
    if disponibilite and disponibilite.regle_horaire and disponibilite.regle_horaire.active:
        return disponibilite.regle_horaire
    try:
        return trouver_regle_horaire(trajet.ligne, trajet.depart_prevu)
    except ValidationError:
        return None


def _tranche_a_un_depart_futur(date_service, regle, maintenant):
    date_locale = timezone.localtime(maintenant).date()
    if date_service < date_locale or regle.intervalle_minutes <= 0:
        return False

    premier = regle.heure_premier_depart.hour * 60 + regle.heure_premier_depart.minute
    ouverture = regle.heure_ouverture.hour * 60 + regle.heure_ouverture.minute
    fermeture = regle.heure_fermeture.hour * 60 + regle.heure_fermeture.minute
    debut_service = lire_heure("heure_debut_service")
    fin_service = lire_heure("heure_fin_service")
    debut_service_minutes = debut_service.hour * 60 + debut_service.minute
    fin_service_minutes = fin_service.hour * 60 + fin_service.minute

    premier_candidat = max(premier, debut_service_minutes)
    if premier_candidat < ouverture:
        premier_candidat += (
            (ouverture - premier_candidat + regle.intervalle_minutes - 1)
            // regle.intervalle_minutes
        ) * regle.intervalle_minutes

    if date_service == date_locale:
        heure_locale = timezone.localtime(maintenant).time().replace(tzinfo=None)
        maintenant_minutes = heure_locale.hour * 60 + heure_locale.minute
        if premier_candidat <= maintenant_minutes:
            premier_candidat += (
                (maintenant_minutes - premier_candidat) // regle.intervalle_minutes + 1
            ) * regle.intervalle_minutes

    limite_inclusive = fermeture == fin_service_minutes
    return (
        premier_candidat <= fin_service_minutes
        and (premier_candidat <= fermeture if limite_inclusive else premier_candidat < fermeture)
    )
