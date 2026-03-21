from django.urls import path
from . import views

app_name = 'network'

urlpatterns = [
    # Switches
    path('',                            views.switch_list,   name='switch_list'),
    path('switches/new/',               views.switch_create, name='switch_create'),
    path('switches/<int:pk>/',          views.switch_detail, name='switch_detail'),
    path('switches/<int:pk>/edit/',     views.switch_update, name='switch_update'),
    path('switches/<int:pk>/delete/',   views.switch_delete, name='switch_delete'),
    path('switches/<int:pk>/qr/',       views.switch_qr_view, name='switch_qr'),

    # Puertos
    path('switches/<int:switch_pk>/ports/<int:port_pk>/edit/', views.port_edit,       name='port_edit'),
    path('switches/<int:switch_pk>/bulk/',                     views.port_bulk_edit,  name='port_bulk_edit'),

    # VLANs
    path('vlans/',                  views.vlan_list,   name='vlan_list'),
    path('vlans/new/',              views.vlan_create, name='vlan_create'),
    path('vlans/<int:pk>/edit/',    views.vlan_update, name='vlan_update'),
    path('vlans/<int:pk>/delete/',  views.vlan_delete, name='vlan_delete'),

    # API
    path('api/search/', views.api_switch_search, name='api_search'),
    path('switches/<int:pk>/sync/',     views.switch_sync,     name='switch_sync'),
    path('switches/<int:pk>/sync-log/', views.switch_sync_log, name='switch_sync_log'),

]
