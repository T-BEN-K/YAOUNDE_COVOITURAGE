from django.urls import path
from .views import accueil, tableau_bord, conducteur_dashboard, passager_dashboard, admin_dashboard, admin_files
from .views import admin_utilisateurs, admin_vehicules, admin_incidents, admin_modifier_vehicule
from .views import admin_parametres

urlpatterns = [
    path("", accueil, name="accueil"),
    path("tableau-bord/", tableau_bord, name="tableau_bord"),
    path("conducteur/", conducteur_dashboard, name="conducteur_dashboard"),
    path("passager/", passager_dashboard, name="passager_dashboard"),
    path("gestion-admin/", admin_dashboard, name="admin_dashboard"),
    path("gestion-admin/files/", admin_files, name="admin_files"),
    path("gestion-admin/utilisateurs/", admin_utilisateurs, name="admin_utilisateurs"),
    path("gestion-admin/vehicules/", admin_vehicules, name="admin_vehicules"),
    path("gestion-admin/vehicules/<int:vehicule_id>/modifier/", admin_modifier_vehicule, name="admin_modifier_vehicule"),
    path("gestion-admin/incidents/", admin_incidents, name="admin_incidents"),
    path("gestion-admin/<str:section>/", admin_parametres, name="admin_parametres"),
]
