from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.conf import settings
from .models import Utilisateur, Conducteur


class InscriptionForm(UserCreationForm):
    role = forms.ChoiceField(choices=((Utilisateur.Role.CONDUCTEUR, "Conducteur"), (Utilisateur.Role.PASSAGER, "Passager")))
    telephone = forms.CharField(max_length=20)

    class Meta:
        model = Utilisateur
        fields = (
            "username",
            "first_name",
            "last_name",
            "sexe",
            "age",
            "email",
            "telephone",
            "role",
            "password1",
            "password2",
        )

class ConnexionForm(AuthenticationForm):
    username = forms.CharField(widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Nom d'utilisateur"}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={"class": "form-control", "placeholder": "Mot de passe"}))


class ProfilForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not settings.MEDIA_UPLOADS_ENABLED:
            self.fields.pop("photo", None)

    class Meta:
        model = Utilisateur
        fields = ("first_name", "last_name", "sexe", "age", "email", "telephone", "photo", "adresse")


class ConducteurForm(forms.ModelForm):
    class Meta:
        model = Conducteur
        fields = ("numero_cni", "numero_permis")
