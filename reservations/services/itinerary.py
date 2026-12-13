def creer_instantane_itineraire(trajet):
    variante = trajet.variante
    etapes = [etape.nom for etape in variante.etapes_ordonnees]
    return {
        "ligne": trajet.ligne.nom,
        "variante": variante.nom,
        "origine": etapes[0] if etapes else None,
        "destination": etapes[-1] if etapes else None,
        "etapes": etapes,
        "distance_km": (
            str(variante.distance_totale)
            if variante.distance_totale is not None
            else None
        ),
        "duree_estimee_minutes": variante.duree_estimee_minutes,
        "statut_verification": variante.statut_verification,
        "source_reference": variante.source_reference,
    }
