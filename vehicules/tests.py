from django.test import TestCase

from utilisateurs.models import Personne
from .models import Vehicule


class CategorieVehiculeTest(TestCase):
    def setUp(self):
        self.conducteur = Personne.objects.create_user(
            username="conducteur-categorie",
            password="Mot-de-passe-123!",
            role=Personne.Role.CONDUCTEUR,
        )

    def test_categorie_est_calculee_aux_seuils_definis(self):
        cas = (
            ((1, 1, 1, 1), Vehicule.Categorie.ECO),
            ((1, 1, 2, 2), Vehicule.Categorie.ECO),
            ((1, 2, 2, 2), Vehicule.Categorie.CONFORT),
            ((2, 2, 3, 3), Vehicule.Categorie.CONFORT),
            ((2, 3, 3, 3), Vehicule.Categorie.CONFORT_PLUS),
            ((3, 3, 3, 4), Vehicule.Categorie.CONFORT_PLUS),
            ((3, 3, 4, 4), Vehicule.Categorie.PRESTIGE),
            ((4, 4, 4, 4), Vehicule.Categorie.PRESTIGE),
        )
        for index, (scores, categorie) in enumerate(cas, start=1):
            vehicule = Vehicule.objects.create(
                conducteur=self.conducteur,
                marque="Toyota",
                modele="Corolla",
                couleur="Blanche",
                immatriculation=f"CAT-{index}",
                capacite_max=5,
                etat_general=scores[0],
                proprete_interieure=scores[1],
                etat_sieges=scores[2],
                niveau_confort=scores[3],
            )
            with self.subTest(scores=scores):
                self.assertEqual(vehicule.categorie, categorie)

    def test_categorie_absente_tant_qu_un_critere_n_est_pas_renseigne(self):
        vehicule = Vehicule.objects.create(
            conducteur=self.conducteur,
            marque="Toyota",
            modele="Corolla",
            couleur="Blanche",
            immatriculation="CAT-INCOMPLET",
            capacite_max=5,
        )

        self.assertIsNone(vehicule.score_confort)
        self.assertIsNone(vehicule.categorie)
        self.assertEqual(vehicule.categorie_display, "À compléter")
