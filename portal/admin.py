from django.contrib import admin
from .models import PortalUser, PortalTicketRequest

@admin.register(PortalUser)
class PortalUserAdmin(admin.ModelAdmin):
    list_display = ['name', 'email', 'department', 'employee_id', 'is_active', 'created_at']
    list_filter  = ['is_active']
    search_fields = ['name', 'email', 'employee_id']

@admin.register(PortalTicketRequest)
class PortalTicketRequestAdmin(admin.ModelAdmin):
    list_display = ['portal_user', 'equipment_code', 'equipment_serial', 'ticket', 'created_at']
