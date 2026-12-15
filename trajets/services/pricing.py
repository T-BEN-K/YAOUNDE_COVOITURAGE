from decimal import Decimal

from trajets.models import Ligne, Tarif
from vehicules.models import Categorie


TARIFS_INDICATIFS = {
    Categorie.Nom.ECO: Decimal("1000.00"),
    Categorie.Nom.CONFORT: Decimal("1500.00"),
    Categorie.Nom.CONFORT_PLUS: Decimal("2000.00"),
    Categorie.Nom.PRESTIGE: Decimal("2500.00"),
}
TARIF_PAR_DEFAUT = Decimal("1000.00")


def initialiser_tarifs_ligne(ligne: Ligne) -> int:
    nombre_cree = 0
    for categorie in Categorie.objects.filter(active=True):
        _, created = Tarif.objects.get_or_create(
            ligne=ligne,
            categorie=categorie,
            defaults={
                "prix": TARIFS_INDICATIFS.get(categorie.nom, TARIF_PAR_DEFAUT),
                "actif": True,
            },
        )
        nombre_cree += int(created)
    return nombre_cree
