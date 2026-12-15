from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.contrib.auth import get_user_model
import os


@require_GET
def health_check(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        User = get_user_model()
        admin = User.objects.filter(username=os.environ.get("DJANGO_ADMIN_USERNAME", "").strip()).first()
        admin_status = {
            "configured": bool(os.environ.get("DJANGO_ADMIN_USERNAME") and os.environ.get("DJANGO_ADMIN_PASSWORD")),
            "account_exists": admin is not None,
            "active": bool(admin and admin.is_active),
            "staff": bool(admin and admin.is_staff),
            "superuser": bool(admin and admin.is_superuser),
            "role": getattr(admin, "role", "") if admin else "",
        }
    except DatabaseError:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok", "admin": admin_status})
