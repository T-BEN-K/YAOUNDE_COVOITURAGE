from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator
from django.db import models


class Personne(AbstractUser):
    class Role(models.TextChoices):
        CONDUCTEUR = "CONDUCTEUR", "Conducteur"
        PASSAGER = "PASSAGER", "Passager"
        ADMINISTRATEUR = "ADMINISTRATEUR", "Administrateur"

    sexe = models.CharField(max_length=30, blank=True)
    age = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MaxValueValidator(120)],
    )
    telephone = models.CharField(max_length=20, unique=True, null=True, blank=True)
    adresse = models.CharField(max_length=255, blank=True)
    photo = models.ImageField(upload_to="utilisateurs/photos/", null=True, blank=True)
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.PASSAGER,
    )

    def est_conducteur(self):
        return self.role == self.Role.CONDUCTEUR

    def est_passager(self):
        return self.role == self.Role.PASSAGER

    def est_administrateur(self):
        return self.role == self.Role.ADMINISTRATEUR or self.is_staff

    def __str__(self):
        return f"{self.username} - {self.get_role_display()}"


class Conducteur(Personne):
    personne_ptr = models.OneToOneField(
        Personne,
        on_delete=models.CASCADE,
        parent_link=True,
        primary_key=True,
        related_name="profil_conducteur",
    )
    numero_cni = models.CharField(max_length=30, unique=True, null=True, blank=True)
    numero_permis = models.CharField(max_length=30, unique=True, null=True, blank=True)

    def __str__(self):
        return f"Conducteur: {self.username}"


class Passager(Personne):
    personne_ptr = models.OneToOneField(
        Personne,
        on_delete=models.CASCADE,
        parent_link=True,
        primary_key=True,
        related_name="profil_passager",
    )
    def __str__(self):
        return f"Passager: {self.username}"
