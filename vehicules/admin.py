from django.conf import settings
from django.contrib import admin
from .models import Categorie, CritereCategorie, Vehicule, EvaluationVehicule


@admin.register(Vehicule)
class VehiculeAdmin(admin.ModelAdmin):
    def get_fields(self, request, obj=None):
        fields = super().get_fields(request, obj)
        if not settings.MEDIA_UPLOADS_ENABLED:
            return [field for field in fields if field != "photo"]
        return fields


admin.site.register(Categorie)
admin.site.register(CritereCategorie)
admin.site.register(EvaluationVehicule)
