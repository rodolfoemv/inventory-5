from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, AuditLog, Activity

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ['username','email','role','is_active','date_joined']
    list_filter = ['role','is_active']
    fieldsets = BaseUserAdmin.fieldsets + (('Extra', {'fields': ('role','phone','department','avatar','theme')}),)

@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ['timestamp','user','action','model_name','object_repr']
    list_filter = ['action']
    readonly_fields = ['user','action','model_name','object_id','object_repr','changes','ip_address','timestamp']

@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = ['timestamp','user','message']
