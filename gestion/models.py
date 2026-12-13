from django.db import models
from django.utils import timezone


class ParametreSysteme(models.Model):
    cle = models.CharField(max_length=100, unique=True)
    valeur = models.TextField()
    description = models.TextField(blank=True)
    modifie_le = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.cle


class Annonce(models.Model):
    titre = models.CharField(max_length=150)
    contenu = models.TextField()
    publie_le = models.DateTimeField(default=timezone.now)
    expire_le = models.DateTimeField(null=True, blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        db_table = "annonces_annonce"
        ordering = ["-publie_le"]

    def est_visible(self):
        return self.active and self.publie_le <= timezone.now() and (
            not self.expire_le or self.expire_le >= timezone.now()
        )

    def __str__(self):
        return self.titre
