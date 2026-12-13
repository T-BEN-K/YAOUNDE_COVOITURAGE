from django.contrib import admin
from .models import (
    Disponibilite,
    Etape,
    Ligne,
    RegleHoraire,
    Tarif,
    Trajet,
    Variante,
    VarianteEtape,
)


class VarianteEtapeInline(admin.TabularInline):
    model = VarianteEtape
    fields = ("ordre", "etape", "distance_depuis_precedente", "distance_totale")
    extra = 0


@admin.register(Etape)
class EtapeAdmin(admin.ModelAdmin):
    list_display = ("nom", "ligne")
    list_filter = ("ligne",)
    fields = ("ligne", "nom")


@admin.register(Variante)
class VarianteAdmin(admin.ModelAdmin):
    list_display = ("nom", "ligne", "statut_verification", "active")
    list_filter = ("ligne", "statut_verification", "active")
    inlines = (VarianteEtapeInline,)

admin.site.register(Ligne)
admin.site.register(RegleHoraire)
admin.site.register(Tarif)
admin.site.register(Disponibilite)
admin.site.register(Trajet)
