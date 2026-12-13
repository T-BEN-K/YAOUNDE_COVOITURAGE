from django.urls import path
from .views import evaluer

urlpatterns = [
    path("<int:reservation_id>/evaluer/", evaluer, name="evaluer"),
]
