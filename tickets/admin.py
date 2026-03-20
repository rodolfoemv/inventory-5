from django.contrib import admin
from .models import Ticket, TicketComment, TicketStatusHistory, ServiceCatalog, TechnicianSpecialty

class CommentInline(admin.TabularInline):
    model = TicketComment; extra = 0
class StatusInline(admin.TabularInline):
    model = TicketStatusHistory; extra = 0; readonly_fields = ['previous_status','new_status','changed_by','created_at']

@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ['number','title','category','priority','status','requester','assigned_to','sla_breached','created_at']
    list_filter = ['status','priority','category','sla_breached']
    search_fields = ['number','title']
    inlines = [CommentInline, StatusInline]

@admin.register(ServiceCatalog)
class ServiceCatalogAdmin(admin.ModelAdmin):
    list_display = ['name','category','sla_hours','default_priority','is_active','sort_order']
    list_filter = ['is_active','category']

@admin.register(TechnicianSpecialty)
class TechnicianSpecialtyAdmin(admin.ModelAdmin):
    list_display = ['technician','service_catalog','proficiency_level','is_available']
