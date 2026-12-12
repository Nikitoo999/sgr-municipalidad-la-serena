from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.urls import re_path
from portal.media_views import protected_evidence_media

admin.site.site_header = "SGR Municipalidad de La Serena"
admin.site.site_title = "Portal de Administración SGR"
admin.site.index_title = "Gestión de Resultados y Control Territorial"

handler403 = "portal.error_views.error_403"
handler404 = "portal.error_views.error_404"
handler500 = "portal.error_views.error_500"

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('portal.urls')),
]

# Evidencias y fotos de tubos siempre pasan por autorización en Django.
urlpatterns += [
    re_path(
        r"^media/(?P<path>(?:evidencias|tubos)/.+)$",
        protected_evidence_media,
        name="protected_evidence_media",
    ),
]

# Solo en desarrollo: Django sirve los demás archivos subidos (MEDIA).
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
