"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path
from .health import database_health_check, health_check

urlpatterns = [
    path('health/', health_check, name='health_check'),
    path('health/database/', database_health_check, name='database_health_check'),
    path('admin/', admin.site.urls),
    path('', include('gestion.urls')),
    path('utilisateurs/', include('utilisateurs.urls')),
    path('vehicules/', include('vehicules.urls')),
    path('trajets/', include('trajets.urls')),
    path('reservations/', include('reservations.urls')),
    path('paiements/', include('paiements.urls')),
    path('incidents/', include('incidents.urls')),
    path('evaluations/', include('evaluations.urls')),
    path('annonces/', include('annonces.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
