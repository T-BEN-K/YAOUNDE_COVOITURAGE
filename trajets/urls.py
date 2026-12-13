from django.urls import path
from .views import rechercher, publier

urlpatterns = [
    path("", rechercher, name="rechercher_trajets"),
    path("publier/", publier, name="publier_trajet"),
]
