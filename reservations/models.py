from django.conf import settings
from django.db import models
from django.utils import timezone


class Reservation(models.Model):
    class Statut(models.TextChoices):
        ATTRIBUEE = "ATTRIBUEE", "Attribuée"
        CONFIRMEE = "CONFIRMEE", "Confirmée"
        EN_COURS = "EN_COURS", "En cours"
        TERMINEE = "TERMINEE", "Terminée"
        ANNULEE = "ANNULEE", "Annulée"

    trajet = models.ForeignKey(
        "trajets.Trajet",
        on_delete=models.CASCADE,
        related_name="reservations",
    )
    passager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reservations",
    )
    date_reservation = models.DateTimeField(default=timezone.now)
    ordre_arrivee = models.PositiveIntegerField()
    nombre_places = models.PositiveIntegerField(default=1)
    itineraire_snapshot = models.JSONField(default=dict, blank=True)
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.ATTRIBUEE)
    prix = models.DecimalField(max_digits=10, decimal_places=2)
    confirmation_passager = models.BooleanField(default=False)
    confirmation_conducteur = models.BooleanField(default=False)
    confirmation_passager_le = models.DateTimeField(null=True, blank=True)
    confirmation_conducteur_le = models.DateTimeField(null=True, blank=True)
    prise_en_charge = models.BooleanField(default=False)

    class Meta:
        ordering = ["date_reservation", "ordre_arrivee"]
        constraints = [
            models.UniqueConstraint(
                fields=["trajet", "ordre_arrivee"],
                name="uniq_reservation_ordre",
            ),
            models.UniqueConstraint(
                fields=["passager"],
                condition=models.Q(statut__in=["ATTRIBUEE", "CONFIRMEE", "EN_COURS"]),
                name="uniq_reservation_active_passager",
            ),
        ]

    def __str__(self):
        return f"{self.passager.username} - {self.trajet}"


class Paiement(models.Model):
    reservation = models.OneToOneField(
        Reservation,
        on_delete=models.CASCADE,
        related_name="paiement",
    )
    montant = models.DecimalField(max_digits=10, decimal_places=2)
    confirmation_passager = models.BooleanField(default=False)
    confirmation_conducteur = models.BooleanField(default=False)
    confirmation_passager_le = models.DateTimeField(null=True, blank=True)
    confirmation_conducteur_le = models.DateTimeField(null=True, blank=True)
    confirme_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "paiements_paiement"

    def __str__(self):
        return "Paiement enregistré" if self.confirme_le else "Aucun paiement enregistré"


class Incident(models.Model):
    class Type(models.TextChoices):
        CONDUCTEUR_ABSENT = "CONDUCTEUR_ABSENT", "Conducteur absent"
        PASSAGER_ABSENT = "PASSAGER_ABSENT", "Passager absent"
        RETARD = "RETARD", "Retard"
        VEHICULE = "VEHICULE", "Problème de véhicule"
        AUTRE = "AUTRE", "Autre"

    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="incidents",
    )
    reservation = models.ForeignKey(
        Reservation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="incidents",
    )
    type = models.CharField(max_length=30, choices=Type.choices)
    description = models.TextField()
    traite = models.BooleanField(default=False)
    traite_le = models.DateTimeField(null=True, blank=True)
    traite_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="incidents_traites",
    )
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "incidents_incident"
        ordering = ["-cree_le"]


class Avis(models.Model):
    reservation = models.OneToOneField(
        Reservation,
        on_delete=models.CASCADE,
        related_name="avis",
    )
    note = models.PositiveSmallIntegerField()
    commentaire = models.TextField(blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "evaluations_avis"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(note__gte=1) & models.Q(note__lte=5),
                name="avis_note_1_a_5",
            ),
        ]


class EvaluationVehicule(models.Model):
    reservation = models.OneToOneField(
        Reservation,
        on_delete=models.CASCADE,
        related_name="evaluation_vehicule",
    )
    note = models.PositiveSmallIntegerField()
    commentaire = models.TextField(blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "vehicules_evaluationvehicule"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(note__gte=1) & models.Q(note__lte=5),
                name="evaluation_vehicule_note_1_a_5",
            ),
        ]
