from django.contrib import admin
from django.urls import include, path

from .health import health_check


urlpatterns = [
    path("health/", health_check, name="health_check"),
    path("admin/", admin.site.urls),
    path("", include("gestion.urls")),
    path("utilisateurs/", include("utilisateurs.urls")),
    path("vehicules/", include("vehicules.urls")),
    path("trajets/", include("trajets.urls")),
    path("reservations/", include("reservations.urls")),
]
