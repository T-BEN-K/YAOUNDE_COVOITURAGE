from django.urls import path

from .views import (
    declarer_disponibilite,
    demarrer_trajet_view,
    publier_trajet,
    rechercher_trajets,
)


urlpatterns = [
    path("", rechercher_trajets, name="rechercher_trajets"),
    path("publier/", publier_trajet, name="publier_trajet"),
    path("disponibilite/", declarer_disponibilite, name="declarer_disponibilite"),
    path(
        "<int:trajet_id>/demarrer/",
        demarrer_trajet_view,
        name="demarrer_trajet",
    ),
]
