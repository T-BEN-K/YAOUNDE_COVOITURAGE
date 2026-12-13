from django.contrib import admin
from .models import Avis, Incident, Paiement, Reservation

admin.site.register([Reservation, Paiement, Incident, Avis])
