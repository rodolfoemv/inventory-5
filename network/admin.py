from django.contrib import admin
from .models import VLAN, Switch, SwitchPort, PortVLANAssignment


@admin.register(VLAN)
class VLANAdmin(admin.ModelAdmin):
    list_display = ['vlan_id', 'name', 'subnet', 'gateway', 'is_active', 'port_count']
    list_filter  = ['is_active']
    search_fields = ['vlan_id', 'name', 'subnet']


class PortInline(admin.TabularInline):
    model = SwitchPort
    extra = 0
    fields = ['port_number', 'port_type', 'mode', 'description', 'connected_device', 'is_active']


class VLANAssignmentInline(admin.TabularInline):
    model = PortVLANAssignment
    extra = 0


@admin.register(Switch)
class SwitchAdmin(admin.ModelAdmin):
    list_display = ['name', 'ip_address', 'location', 'status', 'used_ports', 'total_ports']
    list_filter  = ['status', 'brand']
    search_fields = ['name', 'ip_address', 'serial_number']
    inlines = [PortInline]


@admin.register(SwitchPort)
class SwitchPortAdmin(admin.ModelAdmin):
    list_display = ['switch', 'port_number', 'port_type', 'mode', 'connected_device', 'is_active']
    list_filter  = ['switch', 'mode', 'port_type', 'is_active']
    inlines = [VLANAssignmentInline]
