from datetime import timedelta

from django import forms
from django.db.models import Q
from django.utils import timezone

from .models import Incident, Reservation
from trajets.models import Ligne, RegleHoraire


class IncidentForm(forms.ModelForm):
    class Meta:
        model = Incident
        fields = ("reservation", "type", "motif", "explication")
        widgets = {"explication": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, utilisateur, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["reservation"].queryset = Reservation.objects.filter(
            Q(passager=utilisateur) | Q(trajet__conducteur=utilisateur)
        ).select_related("trajet", "passager")
        self.fields["reservation"].required = True


class EvaluationForm(forms.Form):
    note_conducteur = forms.IntegerField(min_value=1, max_value=5)
    note_vehicule = forms.IntegerField(min_value=1, max_value=5)
    commentaire_conducteur = forms.CharField(required=False, widget=forms.Textarea)
    commentaire_vehicule = forms.CharField(required=False, widget=forms.Textarea)


class CreneauSelect(forms.Select):
    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex, attrs)
        rule = getattr(value, "instance", None)
        if rule is not None:
            option["attrs"]["data-ligne"] = str(rule.ligne_id)
            option["attrs"]["data-jour"] = str(rule.jour_semaine)
        return option


class DemandeTrajetForm(forms.Form):
    ligne = forms.ModelChoiceField(
        queryset=Ligne.objects.none(),
        label="Ligne",
        empty_label="Choisissez une ligne",
    )
    date_service = forms.DateField(
        label="Date souhaitée",
        widget=forms.DateInput(attrs={"type": "date"}),
        initial=lambda: timezone.localdate() + timedelta(days=1),
    )
    regle_horaire = forms.ModelChoiceField(
        queryset=RegleHoraire.objects.none(),
        label="Tranche horaire préférée",
        empty_label="Sans préférence",
        required=False,
        help_text="Facultatif : sans préférence, l'attribution suit l'ordre des départs disponibles.",
        widget=CreneauSelect,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["ligne"].queryset = Ligne.objects.filter(active=True).order_by("nom")
        self.fields["date_service"].widget.attrs["min"] = timezone.localdate().isoformat()
        self.fields["regle_horaire"].queryset = (
            RegleHoraire.objects.filter(active=True, ligne__active=True)
            .select_related("ligne")
            .order_by("ligne__nom", "jour_semaine", "heure_ouverture")
        )
        self.fields["regle_horaire"].label_from_instance = lambda rule: (
            f"{rule.ligne.nom} · {rule.heure_ouverture:%H:%M}–{rule.heure_fermeture:%H:%M}"
        )

    def clean(self):
        cleaned_data = super().clean()
        line = cleaned_data.get("ligne")
        service_date = cleaned_data.get("date_service")
        rule = cleaned_data.get("regle_horaire")
        if line and not line.active:
            self.add_error("ligne", "Cette ligne n'est plus disponible.")
        if service_date and service_date < timezone.localdate():
            self.add_error("date_service", "La date du trajet doit être aujourd'hui ou plus tard.")
        if line and service_date and rule and (
            rule.ligne_id != line.pk
            or rule.jour_semaine != service_date.weekday()
            or not rule.active
        ):
            self.add_error("regle_horaire", "Choisissez une tranche active pour cette ligne et cette date.")
        return cleaned_data
