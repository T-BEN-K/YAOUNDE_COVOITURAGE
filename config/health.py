import logging

from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from trajets.models import Trajet


logger = logging.getLogger(__name__)


@require_GET
def health_check(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            colonnes = {
                colonne.name
                for colonne in connection.introspection.get_table_description(
                    cursor,
                    Trajet._meta.db_table,
                )
            }
    except DatabaseError:
        logger.exception("Health check could not verify the configured database.")
        return JsonResponse({"status": "unavailable"}, status=503)
    colonnes_requises = {
        champ.column
        for champ in Trajet._meta.local_concrete_fields
    }
    colonnes_manquantes = colonnes_requises - colonnes
    if colonnes_manquantes:
        logger.error(
            "Health check found missing columns in %s: %s",
            Trajet._meta.db_table,
            ", ".join(sorted(colonnes_manquantes)),
        )
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})
