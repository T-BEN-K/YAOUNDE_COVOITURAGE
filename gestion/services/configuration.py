from datetime import time

from django.core.exceptions import ValidationError

from gestion.models import ParametreSysteme


VALEURS_PAR_DEFAUT = {
    "heure_debut_service": "08:00",
    "heure_fin_service": "18:00",
    "delai_minimum_depart_minutes": "90",
    "intervalle_depart_minutes": "60",
    "duree_tranche_minutes": "120",
    "ouverture_reservations_avant_minutes": "1440",
}


def lire_parametre(cle):
    valeur = ParametreSysteme.objects.filter(cle=cle).values_list("valeur", flat=True).first()
    if valeur is None:
        try:
            return VALEURS_PAR_DEFAUT[cle]
        except KeyError as error:
            raise ValidationError(f"Le paramètre « {cle} » n'est pas défini.") from error
    return valeur.strip()


def lire_parametre_entier(cle):
    valeur = lire_parametre(cle)
    try:
        resultat = int(valeur)
    except ValueError as error:
        raise ValidationError(f"Le paramètre « {cle} » doit être un nombre entier.") from error
    if resultat < 0:
        raise ValidationError(f"Le paramètre « {cle} » ne peut pas être négatif.")
    return resultat


def lire_heure(cle):
    valeur = lire_parametre(cle)
    try:
        return time.fromisoformat(valeur)
    except ValueError as error:
        raise ValidationError(f"Le paramètre « {cle} » doit respecter le format HH:MM.") from error
