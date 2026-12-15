from decimal import Decimal

from django.core.exceptions import ValidationError

from vehicules.models import Categorie


def calculer_categorie(voiture):
    score = voiture.score_evaluation()
    if score < 4:
        raise ValidationError("Le score du véhicule ne peut pas être inférieur à 4.")
    if score >= 14:
        nom = Categorie.Nom.PRESTIGE
    elif score >= 11:
        nom = Categorie.Nom.CONFORT_PLUS
    elif score >= 7:
        nom = Categorie.Nom.CONFORT
    else:
        nom = Categorie.Nom.ECO
    categorie = Categorie.objects.filter(nom=nom, active=True).first()
    if categorie is None:
        raise ValidationError("La catégorie calculée n'est pas configurée ou n'est plus active.")
    return categorie
