from django.utils import timezone


def etapes_du_trajet(trajet):
    liaisons = list(
        trajet.variante.liaisons_etapes.select_related("etape").order_by("ordre")
    )
    if trajet.sens == trajet.Sens.RETOUR:
        liaisons.reverse()
    return [liaison.etape.nom for liaison in liaisons]


def itineraire_snapshot(trajet):
    return {
        "ligne": trajet.ligne.nom,
        "variante": trajet.variante.nom,
        "sens": trajet.sens,
        "etapes": etapes_du_trajet(trajet),
    }


def trajet_est_echu(trajet):
    return trajet.echeance <= timezone.now()
