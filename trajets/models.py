from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator


class Ligne(models.Model):
    nom = models.CharField(max_length=150, unique=True)
    origine = models.CharField(max_length=150)
    destination = models.CharField(max_length=150, default="Poste central")
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["nom"]

    def __str__(self):
        return self.nom


class Etape(models.Model):
    ligne = models.ForeignKey(Ligne, on_delete=models.CASCADE, related_name="etapes")
    nom = models.CharField(max_length=150)

    class Meta:
        ordering = ["nom"]
        unique_together = ("ligne", "nom")

    def __str__(self):
        return self.nom


class Variante(models.Model):
    class Sens(models.TextChoices):
        ALLER = "ALLER", "Vers le Poste central"
        RETOUR = "RETOUR", "Vers la localité"

    class Verification(models.TextChoices):
        A_VERIFIER = "A_VERIFIER", "À vérifier sur le terrain"
        DEVOIR = "DEVOIR", "Parcours cité dans le cahier"

    ligne = models.ForeignKey(Ligne, on_delete=models.CASCADE, related_name="variantes")
    nom = models.CharField(max_length=150)
    sens = models.CharField(
        max_length=10,
        choices=Sens.choices,
        default=Sens.ALLER,
    )
    distance_totale = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
    )
    duree_estimee_minutes = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1)],
    )
    tarif = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )
    active = models.BooleanField(default=True)
    verification = models.CharField(
        max_length=20,
        choices=Verification.choices,
        default=Verification.A_VERIFIER,
        db_column="statut_verification",
    )
    source_reference = models.TextField(blank=True)
    etapes = models.ManyToManyField(
        Etape,
        through="VarianteEtape",
        related_name="variantes",
    )

    class Meta:
        ordering = ["ligne__nom", "nom"]
        unique_together = ("ligne", "nom")

    def __str__(self):
        return f"{self.ligne.nom} - {self.nom}"


class VarianteEtape(models.Model):
    variante = models.ForeignKey(
        Variante,
        on_delete=models.CASCADE,
        related_name="liaisons_etapes",
    )
    etape = models.ForeignKey(
        Etape,
        on_delete=models.PROTECT,
        related_name="liaisons_variantes",
    )
    ordre = models.PositiveIntegerField()
    distance_depuis_precedente = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["ordre"]
        constraints = [
            models.UniqueConstraint(
                fields=["variante", "ordre"],
                name="uniq_variante_ordre",
            ),
            models.UniqueConstraint(
                fields=["variante", "etape"],
                name="uniq_variante_etape",
            ),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        super().clean()
        if (
            self.variante_id
            and self.etape_id
            and self.variante.ligne_id != self.etape.ligne_id
        ):
            raise ValidationError(
                {"etape": "L'étape doit appartenir à la même ligne que la variante."},
            )

    def __str__(self):
        return f"{self.variante.nom} - {self.ordre}. {self.etape.nom}"


class Disponibilite(models.Model):
    conducteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="disponibilites",
    )
    ligne = models.ForeignKey(Ligne, on_delete=models.CASCADE, related_name="disponibilites")
    variante = models.ForeignKey(
        Variante,
        on_delete=models.PROTECT,
        related_name="disponibilites",
        null=True,
        blank=True,
    )
    vehicule = models.ForeignKey(
        "vehicules.Vehicule",
        on_delete=models.CASCADE,
        related_name="disponibilites",
    )
    depart_prevu = models.DateTimeField()
    active = models.BooleanField(default=True)
    cree_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["depart_prevu"]
        constraints = [
            models.UniqueConstraint(
                fields=["conducteur", "depart_prevu"],
                name="uniq_disponibilite_conducteur_depart",
            ),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        super().clean()
        if (
            self.variante_id
            and self.ligne_id
            and self.variante.ligne_id != self.ligne_id
        ):
            raise ValidationError(
                {"variante": "La variante doit appartenir à la ligne sélectionnée."}
            )
        if (
            self.conducteur_id
            and self.vehicule_id
            and self.vehicule.conducteur_id != self.conducteur_id
        ):
            raise ValidationError(
                {"vehicule": "Le véhicule doit appartenir au conducteur."}
            )

    def __str__(self):
        return f"{self.conducteur.username} - {self.depart_prevu:%d/%m/%Y %H:%M}"


class Trajet(models.Model):
    class Sens(models.TextChoices):
        ALLER = "ALLER", "Vers le Poste central"
        RETOUR = "RETOUR", "Vers la localité"

    class Statut(models.TextChoices):
        OUVERT = "OUVERT", "Ouvert"
        COMPLET = "COMPLET", "Complet"
        EN_COURS = "EN_COURS", "En cours"
        TERMINE = "TERMINE", "Terminé"
        ANNULE = "ANNULE", "Annulé"

    conducteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="trajets",
    )
    vehicule = models.ForeignKey(
        "vehicules.Vehicule",
        on_delete=models.PROTECT,
        related_name="trajets",
    )
    ligne = models.ForeignKey(Ligne, on_delete=models.PROTECT, related_name="trajets")
    variante = models.ForeignKey(Variante, on_delete=models.PROTECT, related_name="trajets")
    sens = models.CharField(max_length=10, choices=Sens.choices, default=Sens.ALLER)
    depart_prevu = models.DateTimeField()
    echeance = models.DateTimeField()
    places_disponibles = models.PositiveIntegerField()
    prix = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.OUVERT)
    commence_le = models.DateTimeField(null=True, blank=True)
    termine_le = models.DateTimeField(null=True, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["depart_prevu"]

    def obtenir_prix(self):
        return self.prix

    def __str__(self):
        return f"{self.ligne.nom} ({self.get_sens_display()}) - {self.depart_prevu:%d/%m/%Y %H:%M}"

    def obtenir_etapes(self):
        from .services import etapes_du_trajet

        return etapes_du_trajet(self)
