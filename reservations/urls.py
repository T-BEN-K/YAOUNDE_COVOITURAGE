from django.urls import path
from .views import (
    annuler_demande,
    annuler_reservation,
    confirmer_prise_charge,
    demander_trajet,
    reserver,
    terminer_reservation,
)

urlpatterns = [
    path("demander/", demander_trajet, name="demander_trajet"),
    path("demander/<int:demande_id>/annuler/", annuler_demande, name="annuler_demande"),
    path("<int:reservation_id>/annuler/", annuler_reservation, name="annuler_reservation"),
    path("<int:trajet_id>/reserver/", reserver, name="reserver"),
    path("<int:reservation_id>/prise/<str:acteur>/", confirmer_prise_charge, name="confirmer_prise_charge"),
    path("<int:reservation_id>/terminer/", terminer_reservation, name="terminer_reservation"),
]
