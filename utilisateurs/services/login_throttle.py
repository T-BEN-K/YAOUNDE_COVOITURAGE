import hashlib

from django.conf import settings
from django.core.cache import cache


def _key(request):
    address = request.META.get("REMOTE_ADDR", "unknown")
    digest = hashlib.sha256(address.encode("utf-8")).hexdigest()
    return f"login-throttle:{digest}"


def est_limite(request):
    return cache.get(_key(request), 0) >= settings.LOGIN_MAX_ATTEMPTS


def enregistrer_echec(request):
    key = _key(request)
    if not cache.add(key, 1, timeout=settings.LOGIN_ATTEMPT_WINDOW_SECONDS):
        cache.incr(key)


def reinitialiser(request):
    cache.delete(_key(request))
