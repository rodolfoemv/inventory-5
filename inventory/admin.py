from django.contrib import admin
from .models import Category, Location, Supplier, Equipment, EquipmentPhoto, Assignment, EquipmentCorrection


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'equipment_count']


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ['name', 'building', 'floor', 'room']


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ['name', 'contact_person', 'email']


class PhotoInline(admin.TabularInline):
    model = EquipmentPhoto
    extra = 0


class AssignmentInline(admin.TabularInline):
    model = Assignment
    extra = 0


@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ['inventory_code', 'name', 'category', 'brand', 'model', 'status', 'assigned_to']
    list_filter  = ['status', 'condition', 'category']
    search_fields = ['inventory_code', 'name', 'serial_number']
    inlines = [PhotoInline, AssignmentInline]


@admin.register(EquipmentCorrection)
class EquipmentCorrectionAdmin(admin.ModelAdmin):
    list_display    = ['equipment', 'field_name', 'requested_by', 'status', 'created_at']
    list_filter     = ['status', 'field_name']
    readonly_fields = ['requested_by', 'equipment', 'original_value',
                       'corrected_value', 'reason', 'created_at']
