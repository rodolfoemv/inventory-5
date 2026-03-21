from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls', namespace='accounts')),
    path('maintenance/', include('maintenance.urls', namespace='maintenance')),
    path('tickets/', include('tickets.urls', namespace='tickets')),
    path('knowledge/', include('knowledge.urls', namespace='knowledge')),
    path('reports/', include('reports.urls', namespace='reports')),
    path('imports/', include('imports.urls', namespace='imports')),
    path('notifications/', include('notifications.urls', namespace='notifications')),
    path('api/', include('inventory.api_urls', namespace='api')),
    path('portal/',   include('portal.urls',  namespace='portal')),
    path('network/',  include('network.urls', namespace='network')),
    path('', include('inventory.urls', namespace='inventory')),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
