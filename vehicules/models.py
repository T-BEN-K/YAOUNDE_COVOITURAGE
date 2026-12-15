from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.conf import settings


class Categorie(models.Model):
    class Nom(models.TextChoices):
        ECO = "ECO", "ECO"
        CONFORT = "CONFORT", "Confort"
        CONFORT_PLUS = "CONFORT PLUS", "Confort plus"
        PRESTIGE = "PRESTIGE", "Prestige"

    nom = models.CharField(max_length=20, choices=Nom.choices, unique=True)
    seuil_minimum = models.PositiveIntegerField(default=0)
    description = models.TextField(blank=True)
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.nom


class CritereCategorie(models.Model):
    categorie = models.ForeignKey(Categorie, on_delete=models.CASCADE, related_name="criteres")
    nom = models.CharField(max_length=100)
    poids = models.DecimalField(max_digits=5, decimal_places=2, default=1)
    seuil = models.PositiveIntegerField(default=50)
    actif = models.BooleanField(default=True)

    class Meta:
        unique_together = ("categorie", "nom")

    def __str__(self):
        return f"{self.categorie.nom} - {self.nom}"


class Vehicule(models.Model):
    class Etat(models.TextChoices):
        EN_ATTENTE = "EN_ATTENTE", "En attente de vérification"
        VERIFIER = "VERIFIER", "Vérifié"
        REFUSE = "REFUSE", "Refusé"
        SUSPENDU = "SUSPENDU", "Suspendu"

    conducteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="vehicules")
    marque = models.CharField(max_length=100)
    modele = models.CharField(max_length=100)
    couleur = models.CharField(max_length=50)
    immatriculation = models.CharField(max_length=30, unique=True)
    capacite_max = models.PositiveIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    categorie = models.ForeignKey(Categorie, on_delete=models.PROTECT, related_name="vehicules")
    espace_interieur = models.PositiveIntegerField(default=50, validators=[MinValueValidator(0), MaxValueValidator(100)])
    etat_general = models.PositiveIntegerField(default=50, validators=[MinValueValidator(0), MaxValueValidator(100)])
    proprete = models.PositiveIntegerField(default=50, validators=[MinValueValidator(0), MaxValueValidator(100)])
    confort = models.PositiveIntegerField(default=50, validators=[MinValueValidator(0), MaxValueValidator(100)])
    statut = models.CharField(max_length=20, choices=Etat.choices, default=Etat.EN_ATTENTE)
    photo = models.ImageField(upload_to="vehicules/", null=True, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    def score_evaluation(self):
        def niveau(valeur):
            if valeur >= 75:
                return 4
            if valeur >= 50:
                return 3
            if valeur >= 25:
                return 2
            return 1

        return sum(
            niveau(valeur)
            for valeur in (
                self.espace_interieur,
                self.etat_general,
                self.proprete,
                self.confort,
            )
        )

    def __str__(self):
        return f"{self.marque} {self.modele} ({self.immatriculation})"


class EvaluationVehicule(models.Model):
    vehicule = models.ForeignKey(Vehicule, on_delete=models.CASCADE, related_name="evaluations_vehicule")
    reservation = models.OneToOneField("reservations.Reservation", on_delete=models.CASCADE, related_name="evaluation_vehicule")
    note = models.PositiveSmallIntegerField()
    commentaire = models.TextField(blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(note__gte=1) & models.Q(note__lte=5), name="evaluation_vehicule_note_1_a_5"),
        ]


Voiture = Vehicule
