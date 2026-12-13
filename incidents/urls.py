from django.urls import path
from .views import signaler

urlpatterns = [
    path("signaler/", signaler, name="signaler_incident"),
]
