from django import forms

from utilisateurs.models import Personne


class AdminUtilisateurForm(forms.ModelForm):
    class Meta:
        model = Personne
        fields = (
            "first_name",
            "last_name",
            "email",
            "telephone",
            "role",
        )
