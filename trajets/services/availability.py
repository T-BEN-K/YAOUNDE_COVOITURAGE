from datetime import datetime, time, timedelta

from django.core.exceptions import ValidationError
from django.utils import timezone

from gestion.services.configuration import lire_heure, lire_parametre_entier
from trajets.models import RegleHoraire


def _depart_dans_regle(depart, regle):
    heure = timezone.localtime(depart).time().replace(tzinfo=None)
    debut_service = lire_heure("heure_debut_service")
    fin_service = lire_heure("heure_fin_service")
    fin_inclusive = regle.heure_fermeture == fin_service and heure == fin_service
    if not debut_service <= heure <= fin_service:
        return False
    if not regle.heure_ouverture <= heure < regle.heure_fermeture and not fin_inclusive:
        return False
    depart_minutes = heure.hour * 60 + heure.minute
    premier_depart = regle.heure_premier_depart.hour * 60 + regle.heure_premier_depart.minute
    return (
        regle.intervalle_minutes > 0
        and depart_minutes >= premier_depart
        and (depart_minutes - premier_depart) % regle.intervalle_minutes == 0
    )


def trouver_regle_horaire(ligne, depart):
    if timezone.is_naive(depart):
        depart = timezone.make_aware(depart, timezone.get_current_timezone())
    if depart <= timezone.now():
        raise ValidationError("Le départ doit être planifié dans le futur.")
    regles = RegleHoraire.objects.filter(
        ligne=ligne,
        jour_semaine=timezone.localtime(depart).weekday(),
        active=True,
    ).order_by("heure_ouverture", "heure_premier_depart")
    regle = next((candidate for candidate in regles if _depart_dans_regle(depart, candidate)), None)
    if regle:
        return regle
    if not regles.exists():
        raise ValidationError("Aucun horaire autorisé n'est configuré pour cette ligne et ce jour.")
    raise ValidationError("L'heure sélectionnée ne correspond pas à un créneau autorisé.")


def initialiser_horaires_ligne(ligne):
    debut = lire_heure("heure_debut_service")
    fin = lire_heure("heure_fin_service")
    duree_tranche = lire_parametre_entier("duree_tranche_minutes")
    intervalle = lire_parametre_entier("intervalle_depart_minutes")
    ouverture_reservations = lire_parametre_entier("ouverture_reservations_avant_minutes")
    if debut >= fin or not duree_tranche or not intervalle:
        raise ValidationError("Les heures de service et les intervalles configurés sont incohérents.")

    debut_minutes = debut.hour * 60 + debut.minute
    fin_minutes = fin.hour * 60 + fin.minute
    for jour in range(7):
        tranche_debut = debut_minutes
        while tranche_debut < fin_minutes:
            tranche_fin = min(tranche_debut + duree_tranche, fin_minutes)
            heure_debut = time(tranche_debut // 60, tranche_debut % 60)
            heure_fin = time(tranche_fin // 60, tranche_fin % 60)
            RegleHoraire.objects.get_or_create(
                ligne=ligne,
                jour_semaine=jour,
                heure_premier_depart=heure_debut,
                defaults={
                    "heure_ouverture": heure_debut,
                    "heure_fermeture": heure_fin,
                    "intervalle_minutes": intervalle,
                    "ouverture_reservations_avant_minutes": ouverture_reservations,
                    "active": True,
                },
            )
            tranche_debut = tranche_fin


def valider_depart_programme(ligne, depart, declaration=None):
    declaration = declaration or timezone.now()
    if timezone.is_naive(declaration):
        declaration = timezone.make_aware(declaration, timezone.get_current_timezone())
    if timezone.is_naive(depart):
        depart = timezone.make_aware(depart, timezone.get_current_timezone())

    delai = timedelta(minutes=lire_parametre_entier("delai_minimum_depart_minutes"))
    if depart < declaration + delai:
        raise ValidationError("Le départ doit respecter le délai minimal après la déclaration.")

    maintenant_local = timezone.localtime(declaration)
    depart_local = timezone.localtime(depart)
    fin_service = lire_heure("heure_fin_service")
    if (
        maintenant_local.time().replace(tzinfo=None) >= fin_service
        and depart_local.date() <= maintenant_local.date()
    ):
        raise ValidationError("Après la fermeture du service, choisissez un départ pour le lendemain.")
    return trouver_regle_horaire(ligne, depart)


def proposer_depart(ligne, declaration=None):
    declaration = declaration or timezone.now()
    if timezone.is_naive(declaration):
        declaration = timezone.make_aware(declaration, timezone.get_current_timezone())
    declaration_locale = timezone.localtime(declaration)
    delai = timedelta(minutes=lire_parametre_entier("delai_minimum_depart_minutes"))
    debut_service = lire_heure("heure_debut_service")
    fin_service = lire_heure("heure_fin_service")
    minimum = declaration + delai
    premiere_date = declaration_locale.date()
    if declaration_locale.time().replace(tzinfo=None) >= fin_service:
        premiere_date += timedelta(days=1)

    for offset in range(14):
        date_service = premiere_date + timedelta(days=offset)
        minimum_jour = max(
            minimum,
            timezone.make_aware(
                datetime.combine(date_service, debut_service),
                timezone.get_current_timezone(),
            ),
        )
        regles = RegleHoraire.objects.filter(
            ligne=ligne,
            jour_semaine=date_service.weekday(),
            active=True,
        ).order_by("heure_ouverture", "heure_premier_depart")
        for regle in regles:
            intervalle = regle.intervalle_minutes
            if intervalle <= 0:
                continue
            premier = regle.heure_premier_depart.hour * 60 + regle.heure_premier_depart.minute
            fermeture = regle.heure_fermeture.hour * 60 + regle.heure_fermeture.minute
            minute = max(premier, regle.heure_ouverture.hour * 60 + regle.heure_ouverture.minute)
            if minute < premier:
                minute = premier
            while minute <= fermeture:
                heure = time(minute // 60, minute % 60)
                if heure > fin_service:
                    break
                candidat = timezone.make_aware(
                    datetime.combine(date_service, heure),
                    timezone.get_current_timezone(),
                )
                if candidat >= minimum_jour and _depart_dans_regle(candidat, regle):
                    return candidat
                minute += intervalle
    raise ValidationError("Aucun créneau autorisé ne respecte le délai minimal dans les 14 prochains jours.")
