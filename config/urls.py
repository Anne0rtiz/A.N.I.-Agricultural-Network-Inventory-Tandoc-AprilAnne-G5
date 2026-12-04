from django.contrib import admin
from django.urls import include, path

from accounts.views import media_file

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("machinery/", include("machinery.urls")),
    path("proxy/", include("proxylog.urls")),
    # Uploaded files (profile photos) are stored in PostgreSQL and served from here,
    # in development and production alike.
    path("media/<path:path>", media_file, name="media_file"),
    path("", include("accounts.urls")),
]
