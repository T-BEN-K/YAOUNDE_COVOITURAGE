from django.conf import settings
from django.db import models
from django.utils import timezone
from trajets.models import Trajet
from vehicules.models import Vehicule


class Reservation(models.Model):
    class Statut(models.TextChoices):
        ATTRIBUEE = "ATTRIBUEE", "Attribuée"
        CONFIRMEE = "CONFIRMEE", "Confirmée"
        EN_COURS = "EN_COURS", "En cours"
        TERMINEE = "TERMINEE", "Terminée"
        ANNULEE = "ANNULEE", "Annulée"

    trajet = models.ForeignKey(Trajet, on_delete=models.CASCADE, related_name="reservations")
    passager = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reservations")
    date_reservation = models.DateTimeField(default=timezone.now)
    ordre_arrivee = models.PositiveIntegerField()
    nombre_places = models.PositiveIntegerField(default=1)
    categorie_acceptee = models.CharField(max_length=20)
    itineraire_snapshot = models.JSONField(default=dict, blank=True)
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.ATTRIBUEE)
    prix = models.DecimalField(max_digits=10, decimal_places=2)
    confirmation_passager = models.BooleanField(default=False)
    confirmation_passager_le = models.DateTimeField(null=True, blank=True)
    confirmation_conducteur = models.BooleanField(default=False)
    confirmation_conducteur_le = models.DateTimeField(null=True, blank=True)
    confirmation_paiement_passager = models.BooleanField(default=False)
    confirmation_paiement_conducteur = models.BooleanField(default=False)
    prise_en_charge = models.BooleanField(default=False)
    prise_en_charge_le = models.DateTimeField(null=True, blank=True)
    fin_passager = models.BooleanField(default=False)
    fin_passager_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["date_reservation", "ordre_arrivee"]
        constraints = [
            models.UniqueConstraint(fields=["trajet", "ordre_arrivee"], name="uniq_reservation_ordre"),
            models.UniqueConstraint(fields=["passager"], condition=models.Q(statut__in=["ATTRIBUEE", "CONFIRMEE", "EN_COURS"]), name="uniq_reservation_active_par_passager"),
        ]
        indexes = [models.Index(fields=["passager", "statut"])]

    def __str__(self):
        return f"{self.passager.username} - {self.trajet}"


class DemandeTrajet(models.Model):
    class Statut(models.TextChoices):
        EN_ATTENTE = "EN_ATTENTE", "En attente d'un véhicule"
        ATTRIBUEE = "ATTRIBUEE", "Véhicule attribué"
        ANNULEE = "ANNULEE", "Annulée"
        EXPIREE = "EXPIREE", "Expirée"

    passager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="demandes_trajet",
    )
    ligne = models.ForeignKey(
        "trajets.Ligne",
        on_delete=models.PROTECT,
        related_name="demandes_trajet",
    )
    regle_horaire = models.ForeignKey(
        "trajets.RegleHoraire",
        on_delete=models.PROTECT,
        related_name="demandes_trajet",
        null=True,
        blank=True,
    )
    date_service = models.DateField()
    date_demande = models.DateTimeField(default=timezone.now)
    statut = models.CharField(
        max_length=12,
        choices=Statut.choices,
        default=Statut.EN_ATTENTE,
    )
    reservation = models.OneToOneField(
        Reservation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="demande_attribuee",
    )

    class Meta:
        ordering = ["date_demande", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["passager"],
                condition=models.Q(statut="EN_ATTENTE"),
                name="unique_demande_attente_passager",
            ),
        ]
        indexes = [
            models.Index(fields=["ligne", "date_service", "regle_horaire", "statut"]),
        ]

    def __str__(self):
        return f"{self.passager.username} - {self.ligne.nom} - {self.date_service}"


class Paiement(models.Model):
    reservation = models.OneToOneField(
        Reservation,
        on_delete=models.CASCADE,
        related_name="paiement",
        db_column="reservation_id",
    )
    conducteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="paiements_recus",
    )
    passager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="paiements_effectues",
    )
    montant = models.DecimalField(max_digits=10, decimal_places=2)
    confirmation_conducteur = models.BooleanField(default=False)
    confirmation_passager = models.BooleanField(default=False)
    confirme_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "paiements_paiement"

    def __str__(self):
        if not self.confirme_le:
            return "Aucun paiement enregistré"
        return f"Paiement enregistré - {self.montant} FCFA"


class Incident(models.Model):
    class Type(models.TextChoices):
        CONDUCTEUR_ABSENT = "CONDUCTEUR_ABSENT", "Conducteur absent"
        PASSAGER_ABSENT = "PASSAGER_ABSENT", "Passager absent"
        ACCIDENT = "ACCIDENT", "Accident"
        COMPORTEMENT = "COMPORTEMENT", "Problème de comportement"
        RETARD = "RETARD", "Retard"
        AUTRE = "AUTRE", "Autre"

    class Etat(models.TextChoices):
        NOUVEAU = "NOUVEAU", "Nouveau"
        EN_COURS = "EN_COURS", "En cours de traitement"
        RESOLU = "RESOLU", "Résolu"
        REJETE = "REJETE", "Rejeté"

    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="incidents")
    reservation = models.ForeignKey(
        Reservation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="incidents",
    )
    trajet = models.ForeignKey(
        Trajet,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="incidents",
    )
    type = models.CharField(max_length=30, choices=Type.choices)
    motif = models.CharField(max_length=150)
    explication = models.TextField()
    etat = models.CharField(max_length=20, choices=Etat.choices, default=Etat.NOUVEAU)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "incidents_incident"
        ordering = ["-cree_le"]

    def __str__(self):
        return f"{self.type} - {self.cree_le:%d/%m/%Y}"


class Avis(models.Model):
    passager = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="avis_donnes")
    conducteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="avis_recus")
    vehicule = models.ForeignKey(Vehicule, on_delete=models.CASCADE, related_name="avis")
    reservation = models.OneToOneField(Reservation, on_delete=models.CASCADE, related_name="avis")
    note = models.PositiveSmallIntegerField()
    commentaire = models.TextField(blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "evaluations_avis"
        constraints = [
            models.CheckConstraint(condition=models.Q(note__gte=1) & models.Q(note__lte=5), name="avis_note_1_a_5"),
        ]

    def __str__(self):
        return f"{self.note}/5 - {self.conducteur.username}"
