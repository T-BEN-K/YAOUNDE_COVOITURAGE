from django import forms

from .models import Avis, EvaluationVehicule, Incident, Reservation


class ReservationForm(forms.ModelForm):
    class Meta:
        model = Reservation
        fields = ("nombre_places",)


class IncidentForm(forms.ModelForm):
    class Meta:
        model = Incident
        fields = ("type", "description")


class AvisForm(forms.ModelForm):
    class Meta:
        model = Avis
        fields = ("note", "commentaire")


class EvaluationVehiculeForm(forms.ModelForm):
    class Meta:
        model = EvaluationVehicule
        fields = ("note", "commentaire")
