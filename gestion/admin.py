from django.contrib import admin
from .models import Annonce, ParametreSysteme


@admin.register(Annonce)
class AnnonceAdmin(admin.ModelAdmin):
    list_display = ("titre", "publie_le", "expire_le", "active")
    list_filter = ("active",)
    search_fields = ("titre", "contenu")
    date_hierarchy = "publie_le"
    ordering = ("-publie_le",)
    list_per_page = 25


@admin.register(ParametreSysteme)
class ParametreSystemeAdmin(admin.ModelAdmin):
    list_display = ("cle", "description", "modifie_le")
    search_fields = ("cle", "description", "valeur")
    readonly_fields = ("modifie_le",)
    list_per_page = 25
