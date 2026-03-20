from django.urls import path
from . import views

app_name = 'portal'

urlpatterns = [
    path('',                              views.portal_home,       name='home'),
    path('find/',                         views.portal_find,       name='find'),
    path('report/<int:equipment_pk>/',    views.portal_report,     name='report'),
    path('success/<int:ticket_pk>/',      views.portal_success,    name='success'),
    path('api/search/',                   views.portal_api_search, name='api_search'),
]
