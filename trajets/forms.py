import unicodedata

from django import forms
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db import models
from django.utils import timezone

from vehicules.models import Vehicule
from trajets.services.availability import proposer_depart, valider_depart_programme
from .models import Etape, Trajet, Ligne, Variante, VarianteEtape


class VarianteForm(forms.ModelForm):
    etapes_ordonnees = forms.CharField(
        label="Étapes, dans l'ordre",
        widget=forms.Textarea(attrs={"rows": 7}),
        help_text="Saisissez une étape par ligne, de l'origine à la destination.",
    )

    class Meta:
        model = Variante
        fields = (
            "ligne",
            "nom",
            "distance_totale",
            "duree_estimee_minutes",
            "statut_verification",
            "source_reference",
            "active",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["etapes_ordonnees"].initial = "\n".join(
                etape.nom for etape in self.instance.etapes_ordonnees
            )

    def clean(self):
        cleaned_data = super().clean()
        line = cleaned_data.get("ligne")
        raw_steps = cleaned_data.get("etapes_ordonnees", "")
        steps = [step.strip() for step in raw_steps.splitlines() if step.strip()]

        if len(steps) < 2:
            self.add_error("etapes_ordonnees", "Indiquez au moins l'origine et la destination.")
            return cleaned_data

        normalized_steps = [self._normalize_name(step) for step in steps]
        if len(set(normalized_steps)) != len(normalized_steps):
            self.add_error("etapes_ordonnees", "Une même étape ne peut pas apparaître plusieurs fois.")

        if line and " - " in line.nom:
            origin, destination = line.nom.split(" - ", 1)
            if normalized_steps[0] != self._normalize_name(origin):
                self.add_error("etapes_ordonnees", f"La première étape doit être « {origin} ».")
            if normalized_steps[-1] != self._normalize_name(destination):
                self.add_error("etapes_ordonnees", f"La dernière étape doit être « {destination} ».")
        return cleaned_data

    @staticmethod
    def _normalize_name(value):
        normalized = "".join(
            character
            for character in unicodedata.normalize("NFKD", value.casefold())
            if not unicodedata.combining(character)
        ).strip()
        if normalized in {"poste central", "poste centrale"}:
            return "poste central"
        return normalized

    def save(self, commit=True):
        variante = super().save(commit=False)
        if commit:
            variante.save()
            self._save_steps(variante)
        return variante

    def _save_steps(self, variante):
        steps = [
            step.strip()
            for step in self.cleaned_data["etapes_ordonnees"].splitlines()
            if step.strip()
        ]
        with transaction.atomic():
            VarianteEtape.objects.filter(variante=variante).delete()
            for order, name in enumerate(steps):
                etape = (
                    Etape.objects.filter(ligne=variante.ligne, nom=name)
                    .order_by("pk")
                    .first()
                )
                if etape is None:
                    etape = Etape.objects.create(
                        ligne=variante.ligne,
                        nom=name,
                        ordre=order,
                    )
                VarianteEtape.objects.create(
                    variante=variante,
                    etape=etape,
                    ordre=order,
                )


class TrajetForm(forms.ModelForm):
    class Programmation(models.TextChoices):
        AUTOMATIQUE = "automatique", "Calculer automatiquement"
        MANUELLE = "manuelle", "Choisir un créneau autorisé"

    mode_programmation = forms.ChoiceField(
        choices=Programmation.choices,
        initial=Programmation.AUTOMATIQUE,
        widget=forms.RadioSelect,
        label="Programmation du départ",
    )

    class Meta:
        model = Trajet
        fields = ("ligne", "variante", "vehicule", "depart_prevu")
        widgets = {
            "depart_prevu": forms.DateTimeInput(
                attrs={"type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            )
        }

    def __init__(self, *args, conducteur=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["depart_prevu"].required = False
        self.fields["depart_prevu"].help_text = (
            "À renseigner uniquement si vous choisissez un créneau manuel."
        )
        if conducteur:
            self.fields["vehicule"].queryset = Vehicule.objects.filter(
                conducteur=conducteur,
                statut=Vehicule.Etat.VERIFIER,
            )
        self.fields["ligne"].queryset = Ligne.objects.filter(active=True)
        self.fields["variante"].queryset = Variante.objects.filter(active=True)

    def clean(self):
        cleaned_data = super().clean()
        ligne = cleaned_data.get("ligne")
        variante = cleaned_data.get("variante")
        depart = cleaned_data.get("depart_prevu")
        mode = cleaned_data.get("mode_programmation")
        if ligne and variante and variante.ligne_id != ligne.id:
            self.add_error("variante", "La variante doit appartenir à la ligne sélectionnée.")
        if ligne and mode == self.Programmation.AUTOMATIQUE:
            try:
                cleaned_data["depart_prevu"] = proposer_depart(ligne)
            except ValidationError as error:
                self.add_error("depart_prevu", error)
        elif ligne and mode == self.Programmation.MANUELLE:
            if not depart:
                self.add_error("depart_prevu", "Choisissez une date et une heure.")
            else:
                if timezone.is_naive(depart):
                    depart = timezone.make_aware(depart, timezone.get_current_timezone())
                    cleaned_data["depart_prevu"] = depart
                try:
                    valider_depart_programme(ligne, depart)
                except ValidationError as error:
                    self.add_error("depart_prevu", error)
        return cleaned_data
