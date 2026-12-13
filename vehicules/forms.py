from django import forms
from django.conf import settings
from .models import Vehicule
from .services import calculer_categorie


class VehiculeForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not settings.MEDIA_UPLOADS_ENABLED:
            self.fields.pop("photo", None)

    class Meta:
        model = Vehicule
        fields = ("marque", "modele", "couleur", "immatriculation", "capacite_max", "espace_interieur", "etat_general", "proprete", "confort", "photo")

    def save(self, conducteur, commit=True):
        voiture = super().save(commit=False)
        voiture.conducteur = conducteur
        voiture.categorie = calculer_categorie(voiture)
        if commit:
            voiture.save()
        return voiture
