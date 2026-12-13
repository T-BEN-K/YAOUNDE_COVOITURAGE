from django.urls import path
from .views import confirmer_paiement

urlpatterns = [
    path("<int:reservation_id>/confirmer/", confirmer_paiement, name="confirmer_paiement"),
]
