from django.urls import path
from .views import mes_vehicules, ajouter_vehicule, modifier_vehicule

urlpatterns = [
    path("", mes_vehicules, name="mes_vehicules"),
    path("ajouter/", ajouter_vehicule, name="ajouter_vehicule"),
    path("<int:vehicule_id>/modifier/", modifier_vehicule, name="modifier_vehicule"),
]
