from .models import Conducteur, Passager, Personne


def role_modifiable(user):
    return not any(
        relation.exists()
        for relation in (
            user.vehicules,
            user.disponibilites,
            user.trajets,
            user.reservations,
            user.incidents,
        )
    )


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
