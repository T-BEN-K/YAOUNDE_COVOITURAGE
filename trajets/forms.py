from datetime import datetime, time

from django import forms
from django.utils import timezone

from .models import (
    Disponibilite,
    Ligne,
    Trajet,
    Variante,
    VarianteEtape,
)
from .services import premier_creneau_admissible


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
            "sens",
            "distance_totale",
            "duree_estimee_minutes",
            "tarif",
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
    class Meta:
        model = Trajet
        fields = (
            "ligne",
            "variante",
            "vehicule",
            "depart_prevu",
            "places_disponibles",
        )

    def clean(self):
        cleaned = super().clean()
        ligne = cleaned.get("ligne")
        variante = cleaned.get("variante")
        vehicule = cleaned.get("vehicule")
        depart = cleaned.get("depart_prevu")
        places = cleaned.get("places_disponibles")

        if ligne and variante and ligne.pk != variante.ligne_id:
            raise forms.ValidationError(
                "La variante doit appartenir à la ligne sélectionnée.",
            )
        if variante and variante.tarif is None:
            self.add_error("variante", "Aucun tarif n'est configuré pour cette variante.")
        if variante and variante.duree_estimee_minutes is None:
            self.add_error(
                "variante",
                "La durée estimée doit être configurée par l'administrateur.",
            )
        if vehicule and vehicule.categorie is None:
            self.add_error(
                "vehicule",
                "Complétez les critères du véhicule pour calculer sa catégorie.",
            )
        if depart and depart <= timezone.now():
            self.add_error("depart_prevu", "Le départ doit être dans le futur.")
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
    CRENEAUX = tuple(
        (str(heure), f"{heure:02d} h")
        for heure in range(8, 19)
    )
    jour = forms.DateField(
        label="Date",
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    creneau = forms.ChoiceField(
        label="Créneau de départ",
        choices=CRENEAUX,
    )

    class Meta:
        model = Disponibilite
        fields = ("ligne", "variante", "vehicule")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["variante"].required = True
        self.fields["variante"].queryset = Variante.objects.filter(active=True)
        ligne_id = self.data.get("ligne") or self.initial.get("ligne")
        if ligne_id:
            try:
                ligne_id = int(ligne_id)
            except (TypeError, ValueError):
                self.fields["variante"].queryset = Variante.objects.none()
            else:
                self.fields["variante"].queryset = Variante.objects.filter(
                    ligne_id=ligne_id,
                    active=True,
                )

    def clean(self):
        cleaned = super().clean()
        ligne = cleaned.get("ligne")
        variante = cleaned.get("variante")
        vehicule = cleaned.get("vehicule")
        if ligne and variante and variante.ligne_id != ligne.pk:
            self.add_error("variante", "Choisissez une variante de la ligne sélectionnée.")
        if variante and (variante.tarif is None or variante.duree_estimee_minutes is None):
            self.add_error(
                "variante",
                "Le tarif et la durée doivent être configurés par l'administration.",
            )
        if vehicule and vehicule.categorie is None:
            self.add_error(
                "vehicule",
                "Complétez les critères du véhicule pour calculer sa catégorie.",
            )
        jour = cleaned.get("jour")
        creneau = cleaned.get("creneau")
        if jour and creneau:
            depart = timezone.make_aware(
                datetime.combine(jour, time(hour=int(creneau))),
                timezone.get_current_timezone(),
            )
            if depart < premier_creneau_admissible():
                self.add_error(
                    "creneau",
                    "Le départ doit respecter le délai minimal de 1 h 30.",
                )
            else:
                cleaned["depart_prevu"] = depart
        return cleaned

    def save(self, commit=True):
        disponibilite = super().save(commit=False)
        disponibilite.depart_prevu = self.cleaned_data["depart_prevu"]
        if commit:
            disponibilite.save()
            self.save_m2m()
        return disponibilite
