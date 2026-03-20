from django.urls import path
from . import views
app_name = 'reports'
urlpatterns = [
    path('', views.report_dashboard, name='dashboard'),
    path('export/inventory/csv/', views.export_inventory_csv, name='export_inventory_csv'),
    path('export/inventory/pdf/', views.export_inventory_pdf, name='export_inventory_pdf'),
    path('export/assignments/csv/', views.export_assignments_csv, name='export_assignments_csv'),
    path('export/maintenance/csv/', views.export_maintenance_csv, name='export_maintenance_csv'),
]
