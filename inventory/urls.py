from django.urls import path
from . import views
app_name = 'inventory'
urlpatterns = [
    path('', views.dashboard, name='home'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('equipment/', views.equipment_list, name='equipment_list'),
    path('equipment/create/', views.equipment_create, name='equipment_create'),
    path('equipment/<int:pk>/', views.equipment_detail, name='equipment_detail'),
    path('equipment/<int:pk>/edit/', views.equipment_update, name='equipment_update'),
    path('equipment/<int:pk>/assign/', views.equipment_assign, name='equipment_assign'),
    path('equipment/<int:pk>/return/', views.equipment_return, name='equipment_return'),
    path('equipment/<int:pk>/add-photo/', views.equipment_add_photo, name='equipment_add_photo'),
    path('categories/', views.category_list, name='category_list'),
    path('categories/create/', views.category_form_view, name='category_create'),
    path('categories/<int:pk>/edit/', views.category_form_view, name='category_edit'),
    path('locations/', views.location_list, name='location_list'),
    path('locations/create/', views.location_form_view, name='location_create'),
    path('locations/<int:pk>/edit/', views.location_form_view, name='location_edit'),
    path('suppliers/', views.supplier_list, name='supplier_list'),
    path('suppliers/create/', views.supplier_form_view, name='supplier_create'),
    path('suppliers/<int:pk>/edit/', views.supplier_form_view, name='supplier_edit'),
    path('qr-scanner/', views.qr_scanner, name='qr_scanner'),
    path('equipment/<int:pk>/qr/', views.equipment_qr_public, name='equipment_qr_public'),
    path('equipment/<int:pk>/generate-qr/', views.equipment_generate_qr, name='equipment_generate_qr'),
    path('equipment/<int:pk>/print-qr/', views.equipment_print_qr, name='equipment_print_qr'),
    path('equipment/print-qr-bulk/', views.equipment_print_qr_bulk, name='equipment_print_qr_bulk'),

    path('api/search/', views.api_search, name='api_search'),
    path('api/hardware-detect/', views.hardware_detect, name='hardware_detect'),
    # Correcciones
    path('corrections/',                          views.correction_list,   name='correction_list'),
    path('equipment/<int:equipment_pk>/correct/', views.correction_create, name='correction_create'),
    path('corrections/<int:pk>/review/',          views.correction_review, name='correction_review'),
]
