from django.urls import path

from .views import (
    confirmer_paiement,
    confirmer_prise,
    evaluer,
    reserver,
    signaler_incident,
)


urlpatterns = [
    path("<int:trajet_id>/reserver/", reserver, name="reserver"),
    path("<int:reservation_id>/prise/", confirmer_prise, name="confirmer_prise"),
    path("<int:reservation_id>/paiement/", confirmer_paiement, name="confirmer_paiement"),
    path("<int:reservation_id>/incident/", signaler_incident, name="signaler_incident"),
    path("<int:reservation_id>/evaluer/", evaluer, name="evaluer"),
]
