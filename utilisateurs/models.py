from django.contrib.auth.models import AbstractUser
from django.db import models
from django.core.validators import MaxValueValidator


class Personne(AbstractUser):
    sexe = models.CharField(max_length=30, blank=True)
    age = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MaxValueValidator(120)],
    )

    class Meta:
        abstract = True


class Utilisateur(Personne):

    class Meta:
        verbose_name = "user"
        verbose_name_plural = "users"

    class Role(models.TextChoices):
        CONDUCTEUR = "CONDUCTEUR", "Conducteur"
        PASSAGER = "PASSAGER", "Passager"
        ADMINISTRATEUR = "ADMINISTRATEUR", "Administrateur"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.PASSAGER
    )

    telephone = models.CharField(
        max_length=20,
        unique=True,
        null=True,
        blank=True
    )
    photo = models.ImageField(upload_to="utilisateurs/photos/", null=True, blank=True)
    adresse = models.CharField(max_length=255, blank=True)

    def est_conducteur(self):
        return self.role == self.Role.CONDUCTEUR

    def est_passager(self):
        return self.role == self.Role.PASSAGER

    def __str__(self):
        return f"{self.username} - {self.get_role_display()}"


class Conducteur(models.Model):
    utilisateur = models.OneToOneField(Utilisateur, on_delete=models.CASCADE, related_name="profil_conducteur")
    numero_cni = models.CharField(max_length=30, unique=True, null=True, blank=True)
    numero_permis = models.CharField(max_length=30, unique=True, null=True, blank=True)
    verifie = models.BooleanField(default=False)

    def __str__(self):
        return f"Conducteur: {self.utilisateur.username}"


class Passager(models.Model):
    utilisateur = models.OneToOneField(Utilisateur, on_delete=models.CASCADE, related_name="profil_passager")
    adresse = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return f"Passager: {self.utilisateur.username}"