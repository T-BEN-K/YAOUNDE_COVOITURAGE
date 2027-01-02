from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Vehicule(models.Model):
    class EtatGeneral(models.IntegerChoices):
        MOYEN = 1, "Moyen"
        BON = 2, "Bon"
        TRES_BON = 3, "Très bon"
        EXCELLENT = 4, "Excellent"

    class Proprete(models.IntegerChoices):
        PEU_PROPRE = 1, "Peu propre"
        CORRECT = 2, "Correctement entretenu"
        TRES_PROPRE = 3, "Très propre"
        IMPECCABLE = 4, "Impeccable"

    class EtatSieges(models.IntegerChoices):
        USURE_VISIBLE = 1, "Usure visible"
        CORRECT = 2, "Correct"
        TRES_BON = 3, "Très bon"
        EXCELLENT = 4, "Excellent"

    class NiveauConfort(models.IntegerChoices):
        BASIQUE = 1, "Basique"
        SATISFAISANT = 2, "Satisfaisant"
        TRES_CONFORTABLE = 3, "Très confortable"
        HAUT_DE_GAMME = 4, "Haut de gamme"

    class Categorie(models.TextChoices):
        ECO = "ECO", "ECO"
        CONFORT = "CONFORT", "CONFORT"
        CONFORT_PLUS = "CONFORT_PLUS", "CONFORT PLUS"
        PRESTIGE = "PRESTIGE", "PRESTIGE"

    conducteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="vehicules",
    )
    marque = models.CharField(max_length=100)
    modele = models.CharField(max_length=100)
    couleur = models.CharField(max_length=50)
    immatriculation = models.CharField(max_length=30, unique=True)
    capacite_max = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    etat_general = models.PositiveSmallIntegerField(
        choices=EtatGeneral.choices,
        null=True,
        blank=True,
    )
    proprete_interieure = models.PositiveSmallIntegerField(
        choices=Proprete.choices,
        null=True,
        blank=True,
    )
    etat_sieges = models.PositiveSmallIntegerField(
        choices=EtatSieges.choices,
        null=True,
        blank=True,
    )
    niveau_confort = models.PositiveSmallIntegerField(
        choices=NiveauConfort.choices,
        null=True,
        blank=True,
    )
    photo = models.ImageField(upload_to="vehicules/", null=True, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.marque} {self.modele} ({self.immatriculation})"

    @property
    def score_confort(self):
        criteres = (
            self.etat_general,
            self.proprete_interieure,
            self.etat_sieges,
            self.niveau_confort,
        )
        return sum(criteres) if all(critere is not None for critere in criteres) else None

    @property
    def categorie(self):
        score = self.score_confort
        if score is None:
            return None
        if score <= 6:
            return self.Categorie.ECO
        if score <= 10:
            return self.Categorie.CONFORT
        if score <= 13:
            return self.Categorie.CONFORT_PLUS
        return self.Categorie.PRESTIGE

    @property
    def categorie_display(self):
        categorie = self.categorie
        return categorie.label if categorie else "À compléter"
