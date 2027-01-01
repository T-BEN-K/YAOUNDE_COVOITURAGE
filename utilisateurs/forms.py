from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import Conducteur, Personne


class InscriptionForm(UserCreationForm):
    role = forms.ChoiceField(
        choices=(
            (Personne.Role.PASSAGER, "Passager"),
            (Personne.Role.CONDUCTEUR, "Conducteur"),
        ),
    )
    telephone = forms.CharField(max_length=20)

    class Meta:
        model = Personne
        fields = (
            "username",
            "first_name",
            "last_name",
            "sexe",
            "age",
            "telephone",
            "role",
            "password1",
            "password2",
        )


class ConnexionForm(AuthenticationForm):
    username = forms.CharField(
        label="Nom d'utilisateur",
        widget=forms.TextInput(
            attrs={"placeholder": "Nom d'utilisateur", "autocomplete": "username"},
        ),
    )
    password = forms.CharField(
        label="Mot de passe",
        widget=forms.PasswordInput(
            attrs={"placeholder": "Mot de passe", "autocomplete": "current-password"},
        ),
    )


class ProfilForm(forms.ModelForm):
    class Meta:
        model = Personne
        fields = (
            "first_name",
            "last_name",
            "sexe",
            "age",
            "email",
            "telephone",
            "adresse",
            "photo",
        )


class ConducteurForm(forms.ModelForm):
    class Meta:
        model = Conducteur
        fields = ("numero_cni", "numero_permis")
