from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Max, Q
from django.utils import timezone

from trajets.models import Disponibilite, Ligne, Trajet, Variante
from trajets.services.availability import (
    proposer_depart,
    valider_depart_programme,
)
from utilisateurs.models import Utilisateur
from vehicules.models import Vehicule
from trajets.services.pricing import initialiser_tarifs_ligne


@transaction.atomic
def publier_trajet(
    conducteur,
    *,
    ligne,
    variante,
    vehicule,
    depart_prevu=None,
    programmer_automatiquement=False,
):
    if conducteur.role != Utilisateur.Role.CONDUCTEUR:
        raise ValidationError("Seul un conducteur peut publier un trajet.")
    ligne = Ligne.objects.select_for_update().get(pk=ligne.pk)
    if not ligne.active:
        raise ValidationError("Cette ligne est désactivée.")
    variante = Variante.objects.filter(pk=variante.pk, ligne=ligne, active=True).first()
    if variante is None:
        raise ValidationError("La variante doit être active et appartenir à cette ligne.")

    try:
        voiture = Vehicule.objects.select_for_update().get(pk=vehicule.pk)
    except Vehicule.DoesNotExist as error:
        raise ValidationError("Le véhicule sélectionné n'existe plus.") from error
    if voiture.conducteur_id != conducteur.id or voiture.statut != Vehicule.Etat.VERIFIER:
        raise ValidationError("Seul un véhicule vérifié appartenant au conducteur peut être utilisé.")

    maintenant = timezone.now()
    if programmer_automatiquement:
        depart_prevu = proposer_depart(ligne, maintenant)
    if depart_prevu is None:
        raise ValidationError("Sélectionnez un départ ou choisissez la programmation automatique.")
    if timezone.is_naive(depart_prevu):
        depart_prevu = timezone.make_aware(depart_prevu, timezone.get_current_timezone())
    regle = valider_depart_programme(ligne, depart_prevu, maintenant)
    duree = regle.duree_estimee_minutes or ligne.duree_estimee_minutes
    duree_embarquement = ligne.duree_embarquement_minutes
    if duree is None or duree_embarquement is None:
        raise ValidationError(
            "La durée du trajet et la durée d'embarquement doivent être configurées pour cette ligne."
        )

    echeance = depart_prevu + timedelta(minutes=duree + duree_embarquement)
    tarif = ligne.tarifs.filter(categorie=voiture.categorie, actif=True).first()
    if tarif is None:
        initialiser_tarifs_ligne(ligne)
        tarif = ligne.tarifs.filter(categorie=voiture.categorie, actif=True).first()
    if tarif is None:
        raise ValidationError("Le tarif de cette ligne et de cette catégorie n'est pas encore configuré.")
    course_incompatible = Trajet.objects.select_for_update().filter(
        statut__in=[Trajet.Statut.OUVERT, Trajet.Statut.COMPLET, Trajet.Statut.EN_COURS],
        depart_prevu__lt=echeance,
        echeance__gt=depart_prevu,
    ).filter(Q(conducteur=conducteur) | Q(vehicule=voiture)).exists()
    if course_incompatible:
        raise ValidationError("Le conducteur ou le véhicule est déjà engagé sur un trajet à cette période.")

    trajet = Trajet.objects.create(
        conducteur=conducteur,
        vehicule=voiture,
        ligne=ligne,
        variante=variante,
        depart_prevu=depart_prevu,
        reservations_ouvertes_le=depart_prevu - timedelta(
            minutes=regle.ouverture_reservations_avant_minutes
        ),
        echeance=echeance,
        duree_estimee_minutes=duree,
        duree_embarquement_minutes=duree_embarquement,
        places_disponibles=voiture.capacite_max,
        prix=tarif.prix,
    )
    date_service = timezone.localtime(depart_prevu).date()
    dernier_rang = (
        Disponibilite.objects.filter(
            ligne=ligne,
            date_service=date_service,
            regle_horaire=regle,
        ).aggregate(maximum=Max("rang_file"))["maximum"]
        or 0
    )
    try:
        with transaction.atomic():
            Disponibilite.objects.create(
                conducteur=conducteur,
                ligne=ligne,
                vehicule=voiture,
                depart_prevu=depart_prevu,
                regle_horaire=regle,
                trajet=trajet,
                date_service=date_service,
                date_declaration=maintenant,
                rang_file=dernier_rang + 1,
            )
    except IntegrityError as error:
        raise ValidationError("Une disponibilité existe déjà pour ce conducteur à cette heure.") from error
    from reservations.services.queue import attribuer_demandes_pour_trajet

    attribuer_demandes_pour_trajet(trajet)
    return trajet
