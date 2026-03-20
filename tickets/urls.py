from django.urls import path
from . import views
app_name = 'tickets'
urlpatterns = [
    path('', views.ticket_list, name='list'),
    path('create/', views.ticket_create, name='create'),
    path('pool/', views.ticket_pool, name='pool'),
    path('<int:pk>/', views.ticket_detail, name='detail'),
    path('<int:pk>/status/', views.ticket_change_status, name='change_status'),
    path('<int:pk>/take/', views.ticket_take, name='take'),
    path('metrics/', views.ticket_metrics, name='metrics'),
    path('services/', views.service_catalog_list, name='service_catalog'),
    path('services/create/', views.service_catalog_form, name='service_create'),
    path('services/<int:pk>/edit/', views.service_catalog_form, name='service_edit'),
    path('specialties/', views.technician_specialties_view, name='specialties'),
]
