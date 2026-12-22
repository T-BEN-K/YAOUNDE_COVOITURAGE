from django.contrib.auth.views import LogoutView
from django.urls import path

from .views import connexion, inscription, profil


urlpatterns = [
    path("inscription/", inscription, name="inscription"),
    path("connexion/", connexion, name="connexion"),
    path("deconnexion/", LogoutView.as_view(), name="deconnexion"),
    path("profil/", profil, name="profil"),
]
