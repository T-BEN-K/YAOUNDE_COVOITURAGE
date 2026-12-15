from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from vehicules.models import Vehicule


class Ligne(models.Model):
    nom = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    active = models.BooleanField(default=True)
    duree_estimee_minutes = models.PositiveIntegerField(default=90)
    duree_embarquement_minutes = models.PositiveIntegerField(default=15)

    class Meta:
        ordering = ["nom"]

    def __str__(self):
        return self.nom


class Etape(models.Model):
    ligne = models.ForeignKey(Ligne, on_delete=models.CASCADE, related_name="etapes")
    nom = models.CharField(max_length=150)
    ordre = models.PositiveIntegerField()
    distance_depuis_precedente = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    distance_totale = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)

    class Meta:
        ordering = ["ligne", "ordre", "pk"]

    def __str__(self):
        return f"{self.ligne.nom} - {self.nom}"


class Variante(models.Model):
    class StatutVerification(models.TextChoices):
        A_VERIFIER = "A_VERIFIER", "À confirmer sur le terrain"
        DOCUMENT = "DOCUMENT", "Parcours cité dans le devoir"
        AXE_OFFICIEL = "AXE_OFFICIEL", "Axe routier officiel, arrêts à confirmer"
        CARTOGRAPHIE = "CARTOGRAPHIE", "Continuité cartographique, desserte à confirmer"

    ligne = models.ForeignKey(Ligne, on_delete=models.CASCADE, related_name="variantes")
    nom = models.CharField(max_length=150)
    distance_totale = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    duree_estimee_minutes = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Laisser vide si la durée n'est pas étayée par une source fiable.",
    )
    statut_verification = models.CharField(
        max_length=20,
        choices=StatutVerification.choices,
        default=StatutVerification.A_VERIFIER,
    )
    source_reference = models.TextField(
        blank=True,
        help_text="Source et limites de vérification du parcours.",
    )
    active = models.BooleanField(default=True)
    etapes = models.ManyToManyField(
        Etape,
        through="VarianteEtape",
        related_name="variantes",
        blank=True,
    )

    @property
    def etapes_ordonnees(self):
        return [
            liaison.etape
            for liaison in self.etape_liaisons.select_related("etape").all()
        ]

    def __str__(self):
        if self.distance_totale is None:
            return f"{self.nom} - {self.ligne.nom}"
        return f"{self.nom} ({self.distance_totale} km)"


class VarianteEtape(models.Model):
    variante = models.ForeignKey(
        Variante,
        on_delete=models.CASCADE,
        related_name="etape_liaisons",
    )
    etape = models.ForeignKey(
        Etape,
        on_delete=models.CASCADE,
        related_name="variante_liaisons",
    )
    ordre = models.PositiveIntegerField(default=0)
    distance_depuis_precedente = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
    )
    distance_totale = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["ordre", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["variante", "ordre"],
                name="uniq_variante_etape_ordre",
            ),
            models.UniqueConstraint(
                fields=["variante", "etape"],
                name="uniq_variante_etape_etape",
            ),
        ]

    def clean(self):
        super().clean()
        if (
            self.variante_id
            and self.etape_id
            and self.variante.ligne_id != self.etape.ligne_id
        ):
            raise ValidationError({"etape": "L'étape doit appartenir à la même ligne que la variante."})

    def __str__(self):
        return f"{self.variante} - {self.ordre + 1}. {self.etape.nom}"


class RegleHoraire(models.Model):
    ligne = models.ForeignKey(Ligne, on_delete=models.CASCADE, related_name="regles_horaires")
    jour_semaine = models.PositiveSmallIntegerField()
    heure_ouverture = models.TimeField()
    heure_fermeture = models.TimeField()
    heure_premier_depart = models.TimeField()
    intervalle_minutes = models.PositiveIntegerField(default=60)
    duree_estimee_minutes = models.PositiveIntegerField(null=True, blank=True)
    ouverture_reservations_avant_minutes = models.PositiveIntegerField(default=1440)
    active = models.BooleanField(default=True)

    class Meta:
        unique_together = ("ligne", "jour_semaine", "heure_premier_depart")

    def __str__(self):
        return f"{self.ligne.nom} - jour {self.jour_semaine}"


class Tarif(models.Model):
    ligne = models.ForeignKey(Ligne, on_delete=models.CASCADE, related_name="tarifs")
    categorie = models.ForeignKey("vehicules.Categorie", on_delete=models.CASCADE, related_name="tarifs")
    prix = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("1000.00"),
        help_text="Tarif indicatif en FCFA par passager; à vérifier et ajuster selon la ligne.",
    )
    actif = models.BooleanField(default=True)

    class Meta:
        unique_together = ("ligne", "categorie")

    def __str__(self):
        return f"{self.ligne.nom} - {self.categorie.nom}: {self.prix} FCFA"


class Disponibilite(models.Model):
    conducteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="disponibilites")
    ligne = models.ForeignKey(Ligne, on_delete=models.CASCADE, related_name="disponibilites")
    vehicule = models.ForeignKey(Vehicule, on_delete=models.CASCADE, related_name="disponibilites")
    regle_horaire = models.ForeignKey(
        RegleHoraire,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="disponibilites",
    )
    trajet = models.OneToOneField(
        "Trajet",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="disponibilite",
    )
    depart_prevu = models.DateTimeField()
    date_service = models.DateField(null=True, blank=True)
    date_declaration = models.DateTimeField(null=True, blank=True)
    rang_file = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["date_service", "regle_horaire__heure_ouverture", "rang_file", "depart_prevu"]
        constraints = [
            models.UniqueConstraint(fields=["conducteur", "depart_prevu"], name="uniq_disponibilite_conducteur_depart"),
            models.UniqueConstraint(
                fields=["ligne", "date_service", "regle_horaire", "rang_file"],
                condition=models.Q(rang_file__gt=0),
                name="uniq_disponibilite_file_rang",
            ),
        ]

    def __str__(self):
        return f"{self.conducteur.username} - {self.depart_prevu}"


class Trajet(models.Model):
    class Statut(models.TextChoices):
        OUVERT = "OUVERT", "Ouvert aux réservations"
        COMPLET = "COMPLET", "Complet"
        EN_COURS = "EN_COURS", "En cours"
        TERMINE = "TERMINE", "Terminé"
        ANNULE = "ANNULE", "Annulé"

    conducteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="trajets")
    vehicule = models.ForeignKey(Vehicule, on_delete=models.PROTECT, related_name="trajets")
    ligne = models.ForeignKey(Ligne, on_delete=models.PROTECT, related_name="trajets")
    variante = models.ForeignKey(Variante, on_delete=models.PROTECT, related_name="trajets")
    depart_prevu = models.DateTimeField()
    reservations_ouvertes_le = models.DateTimeField(null=True, blank=True)
    echeance = models.DateTimeField()
    duree_estimee_minutes = models.PositiveIntegerField(null=True, blank=True)
    duree_embarquement_minutes = models.PositiveIntegerField(null=True, blank=True)
    places_disponibles = models.PositiveIntegerField()
    prix = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.OUVERT)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["depart_prevu"]
        indexes = [models.Index(fields=["statut", "depart_prevu"])]

    def places_restantes(self):
        from reservations.services import places_restantes
        return places_restantes(self)

    def obtenir_prix(self):
        if self.prix is not None:
            return self.prix
        tarif = self.ligne.tarifs.filter(categorie=self.vehicule.categorie, actif=True).first()
        return tarif.prix if tarif else None

    def termine_si_echu(self):
        from reservations.services import cloturer_trajet_si_echu
        return cloturer_trajet_si_echu(self)

    def __str__(self):
        return f"{self.ligne.nom} - {self.depart_prevu:%d/%m/%Y %H:%M}"
