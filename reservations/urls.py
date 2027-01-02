from django.urls import path

from .views import (
    confirmer_paiement,
    confirmer_prise,
    annuler_reservation_view,
    evaluer,
    reserver,
    signaler_incident,
)


urlpatterns = [
    path("<int:trajet_id>/reserver/", reserver, name="reserver"),
    path(
        "<int:reservation_id>/annuler/",
        annuler_reservation_view,
        name="annuler_reservation",
    ),
    path("<int:reservation_id>/prise/", confirmer_prise, name="confirmer_prise"),
    path("<int:reservation_id>/paiement/", confirmer_paiement, name="confirmer_paiement"),
    path("<int:reservation_id>/incident/", signaler_incident, name="signaler_incident"),
    path("<int:reservation_id>/evaluer/", evaluer, name="evaluer"),
]
