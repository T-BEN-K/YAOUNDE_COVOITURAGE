from django.urls import path

from .views import declarer_disponibilite, publier_trajet, rechercher_trajets


urlpatterns = [
    path("", rechercher_trajets, name="rechercher_trajets"),
    path("publier/", publier_trajet, name="publier_trajet"),
    path("disponibilite/", declarer_disponibilite, name="declarer_disponibilite"),
]
