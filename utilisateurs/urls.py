from django.contrib.auth.views import LogoutView
from django.urls import path
from .views import inscription, connexion, profil

urlpatterns = [
    path("inscription/", inscription, name="inscription"),
    path("connexion/", connexion, name="connexion"),
    path("deconnexion/", LogoutView.as_view(next_page="accueil"), name="deconnexion"),
    path("profil/", profil, name="profil"),
]
