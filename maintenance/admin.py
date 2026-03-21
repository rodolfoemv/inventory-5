from django.contrib import admin
from .models import MaintenanceRecord

@admin.register(MaintenanceRecord)
class MaintenanceRecordAdmin(admin.ModelAdmin):
    list_display = ['equipment','title','maintenance_type','status','scheduled_date','completed_date']
    list_filter = ['maintenance_type','status']
