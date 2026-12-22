from django import forms

from .models import Vehicule


class VehiculeForm(forms.ModelForm):
    class Meta:
        model = Vehicule
        fields = (
            "marque",
            "modele",
            "couleur",
            "immatriculation",
            "capacite_max",
            "photo",
        )


class AdminVehiculeForm(forms.ModelForm):
    class Meta:
        model = Vehicule
        fields = (
            "conducteur",
            "marque",
            "modele",
            "couleur",
            "immatriculation",
            "capacite_max",
            "photo",
        )
