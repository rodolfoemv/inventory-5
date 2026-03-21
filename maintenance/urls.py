from django.urls import path
from . import views
app_name = 'maintenance'
urlpatterns = [
    path('', views.maintenance_list, name='list'),
    path('create/', views.maintenance_create, name='create'),
    path('<int:pk>/complete/', views.maintenance_complete, name='complete'),
]
