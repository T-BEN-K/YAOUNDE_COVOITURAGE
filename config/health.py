from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.contrib.auth import get_user_model
from django.conf import settings
import os


@require_GET
def health_check(request):
    return JsonResponse({"status": "ok"})


@require_GET
def database_health_check(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        username = os.environ.get("DJANGO_ADMIN_USERNAME", "").strip()
        password = os.environ.get("DJANGO_ADMIN_PASSWORD", "")
        if not getattr(settings, "IS_PRODUCTION", False):
            return JsonResponse({"status": "ok"})
        if not username or not password:
            return JsonResponse({"status": "ok"})
        User = get_user_model()
        admin = User.objects.filter(username=username).first()
        admin_status = {
            "configured": True,
            "account_exists": admin is not None,
            "password_matches": bool(admin and admin.check_password(password)),
            "active": bool(admin and admin.is_active),
            "staff": bool(admin and admin.is_staff),
            "superuser": bool(admin and admin.is_superuser),
            "role": getattr(admin, "role", "") if admin else "",
        }
    except DatabaseError:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok", "admin": admin_status})
