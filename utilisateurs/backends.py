import hmac
import os

from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class AdministratorEnvironmentBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        environment_username = os.environ.get("DJANGO_ADMIN_USERNAME", "").strip()
        environment_password = os.environ.get("DJANGO_ADMIN_PASSWORD", "")

        if not environment_username or not environment_password:
            return None
        if username is None:
            username = kwargs.get(self.username_field)
        if not isinstance(username, str) or not isinstance(password, str):
            return None
        if not hmac.compare_digest(username, environment_username):
            return None
        if not hmac.compare_digest(password, environment_password):
            return None

        User = get_user_model()
        user, created = User.objects.get_or_create(
            username=environment_username,
            defaults={
                "role": User.Role.ADMINISTRATEUR,
                "is_staff": True,
                "is_superuser": True,
                "is_active": True,
            },
        )
        if not created:
            user.role = User.Role.ADMINISTRATEUR
            user.is_staff = True
            user.is_superuser = True
            user.is_active = True

        if not user.check_password(environment_password):
            user.set_password(environment_password)
        user.save()
        return user
