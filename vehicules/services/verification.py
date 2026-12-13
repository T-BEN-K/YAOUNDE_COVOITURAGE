from django.core.exceptions import ValidationError
from django.db import transaction

from vehicules.models import Vehicule


@transaction.atomic
def changer_statut_vehicule(vehicule_id, statut):
    if statut not in dict(Vehicule.Etat.choices):
        raise ValidationError("Statut de véhicule invalide.")
    try:
        vehicule = Vehicule.objects.select_for_update().get(pk=vehicule_id)
    except Vehicule.DoesNotExist as error:
        raise ValidationError("Ce véhicule n'existe plus.") from error
    vehicule.statut = statut
    vehicule.save(update_fields=["statut", "modifie_le"])
    return vehicule
