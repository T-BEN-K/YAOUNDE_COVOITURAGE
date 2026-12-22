from django.db.models import Q

from .models import Conducteur, Passager, Personne


def synchroniser_profil_role(user):
    if user.role == Personne.Role.CONDUCTEUR:
        Conducteur.objects.get_or_create(personne_ptr=user)
        # L'ajout du sous-type réinitialise temporairement les champs hérités.
        user.save()
        Passager.objects.filter(personne_ptr=user).delete()
    elif user.role == Personne.Role.PASSAGER:
        Passager.objects.get_or_create(personne_ptr=user)
        # L'ajout du sous-type réinitialise temporairement les champs hérités.
        user.save()
        Conducteur.objects.filter(personne_ptr=user).delete()
    else:
        Conducteur.objects.filter(personne_ptr=user).delete()
        Passager.objects.filter(personne_ptr=user).delete()


def peut_suspendre(administrateur, cible):
    if administrateur.pk == cible.pk:
        return False
    if cible.est_administrateur():
        actifs = Personne.objects.filter(is_active=True).filter(
            Q(role=Personne.Role.ADMINISTRATEUR) | Q(is_staff=True),
        ).count()
        return actifs > 1
    return True
