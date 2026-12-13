from decimal import Decimal

from django.core.exceptions import ValidationError

from vehicules.models import Categorie


def calculer_categorie(voiture):
    valeurs = {
        "espace intérieur": voiture.espace_interieur,
        "espace interieur": voiture.espace_interieur,
        "espace": voiture.espace_interieur,
        "état général": voiture.etat_general,
        "etat general": voiture.etat_general,
        "état": voiture.etat_general,
        "propreté": voiture.proprete,
        "proprete": voiture.proprete,
        "confort": voiture.confort,
    }
    categories_admissibles = []
    categories = Categorie.objects.filter(active=True).prefetch_related("criteres").order_by(
        "seuil_minimum",
        "pk",
    )
    for categorie in categories:
        criteres = [critere for critere in categorie.criteres.all() if critere.actif]
        if not criteres:
            score = voiture.score_evaluation()
            criteres_valides = True
        else:
            poids_total = sum((critere.poids for critere in criteres), start=Decimal("0"))
            if poids_total <= 0:
                continue
            score = sum(
                (
                    Decimal(valeurs.get(critere.nom.strip().lower(), 0)) * critere.poids
                    for critere in criteres
                ),
                start=Decimal("0"),
            ) / poids_total
            criteres_valides = all(
                valeurs.get(critere.nom.strip().lower(), -1) >= critere.seuil
                for critere in criteres
            )
        if score >= categorie.seuil_minimum and criteres_valides:
            categories_admissibles.append(categorie)
    if not categories_admissibles:
        raise ValidationError("Aucune catégorie active ne correspond aux critères de cette voiture.")
    return categories_admissibles[-1]
