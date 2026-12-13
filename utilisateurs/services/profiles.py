from django.db import transaction

from utilisateurs.models import Conducteur, Passager, Utilisateur


@transaction.atomic
def synchroniser_profil_role(utilisateur):
    if utilisateur.role == Utilisateur.Role.CONDUCTEUR:
        profil, _ = Conducteur.objects.get_or_create(utilisateur=utilisateur)
        return profil
    if utilisateur.role == Utilisateur.Role.PASSAGER:
        profil, _ = Passager.objects.get_or_create(utilisateur=utilisateur)
        return profil
    return None


@transaction.atomic
def enregistrer_profil_conducteur(utilisateur, formulaire):
    profil = formulaire.save(commit=False)
    profil.utilisateur = utilisateur
    profil.save()
    formulaire.save_m2m()
    return profil
