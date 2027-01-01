from django.urls import path

from .views import (
    accueil,
    admin_dashboard,
    admin_incidents,
    admin_marquer_incident_traite,
    admin_parametres,
    admin_utilisateurs,
    conducteur_dashboard,
    passager_dashboard,
    tableau_bord,
)


urlpatterns = [
    path("", accueil, name="accueil"),
    path("tableau-bord/", tableau_bord, name="tableau_bord"),
    path("conducteur/", conducteur_dashboard, name="conducteur_dashboard"),
    path("passager/", passager_dashboard, name="passager_dashboard"),
    path("gestion-admin/", admin_dashboard, name="admin_dashboard"),
    path("gestion-admin/incidents/", admin_incidents, name="admin_incidents"),
    path(
        "gestion-admin/incidents/<int:incident_id>/traiter/",
        admin_marquer_incident_traite,
        name="admin_marquer_incident_traite",
    ),
    path("gestion-admin/utilisateurs/", admin_utilisateurs, name="admin_utilisateurs"),
    path(
        "gestion-admin/<str:section>/",
        admin_parametres,
        name="admin_parametres",
    ),
]
