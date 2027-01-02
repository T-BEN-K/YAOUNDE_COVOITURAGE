from django import forms

from .models import Vehicule


CRITERES_CONFORT = (
    "etat_general",
    "proprete_interieure",
    "etat_sieges",
    "niveau_confort",
)


class VehiculeForm(forms.ModelForm):
    class Meta:
        model = Vehicule
        fields = (
            "marque",
            "modele",
            "couleur",
            "immatriculation",
            "capacite_max",
            *CRITERES_CONFORT,
            "photo",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in CRITERES_CONFORT:
            self.fields[field_name].required = True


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
            *CRITERES_CONFORT,
            "photo",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in CRITERES_CONFORT:
            self.fields[field_name].required = True
