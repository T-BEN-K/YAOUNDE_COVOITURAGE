from django import forms

from .models import (
    Disponibilite,
    Ligne,
    Trajet,
    Variante,
    VarianteEtape,
)


class LigneForm(forms.ModelForm):
    class Meta:
        model = Ligne
        fields = ("nom", "origine", "destination", "active")


class VarianteForm(forms.ModelForm):
    class Meta:
        model = Variante
        fields = (
            "ligne",
            "nom",
            "distance_totale",
            "active",
            "verification",
            "source_reference",
        )


class VarianteEtapeForm(forms.ModelForm):
    class Meta:
        model = VarianteEtape
        fields = ("variante", "etape", "ordre", "distance_depuis_precedente")

    def clean(self):
        cleaned = super().clean()
        variante = cleaned.get("variante")
        etape = cleaned.get("etape")
        if variante and etape and variante.ligne_id != etape.ligne_id:
            raise forms.ValidationError(
                "L'étape doit appartenir à la même ligne que la variante.",
            )
        return cleaned


class TrajetForm(forms.ModelForm):
    prix = forms.DecimalField(
        min_value=0,
        max_digits=10,
        decimal_places=2,
        label="Prix",
    )

    class Meta:
        model = Trajet
        fields = (
            "ligne",
            "variante",
            "sens",
            "vehicule",
            "depart_prevu",
            "echeance",
            "places_disponibles",
            "prix",
        )

    def clean(self):
        cleaned = super().clean()
        ligne = cleaned.get("ligne")
        variante = cleaned.get("variante")
        vehicule = cleaned.get("vehicule")
        depart = cleaned.get("depart_prevu")
        echeance = cleaned.get("echeance")
        places = cleaned.get("places_disponibles")

        if ligne and variante and ligne.pk != variante.ligne_id:
            raise forms.ValidationError(
                "La variante doit appartenir à la ligne sélectionnée.",
            )
        if depart and echeance and echeance <= depart:
            raise forms.ValidationError(
                "L'échéance doit être après l'heure de départ.",
            )
        if vehicule and places and places > vehicule.capacite_max:
            raise forms.ValidationError(
                "Les places disponibles ne peuvent pas dépasser la capacité du véhicule.",
            )
        if places is not None and places < 1:
            raise forms.ValidationError(
                "Le trajet doit proposer au moins une place.",
            )
        return cleaned


class DisponibiliteForm(forms.ModelForm):
    class Meta:
        model = Disponibilite
        fields = ("ligne", "vehicule", "depart_prevu")
