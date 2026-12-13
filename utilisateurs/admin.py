from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import Utilisateur, Conducteur, Passager


@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):

    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "role",
        "telephone",
        "is_staff",
    )

    fieldsets = list(UserAdmin.fieldsets or ()) + [
        ("Informations complémentaires", {
            "fields": ("role", "telephone", "adresse")
        }),
    ]

    add_fieldsets = list(UserAdmin.add_fieldsets or ()) + [
        ("Informations complémentaires", {
            "fields": ("role", "telephone")
        }),
    ]


admin.site.register(Conducteur)
admin.site.register(Passager)