from rest_framework import serializers
from .models import Equipment, Category, Location, Supplier, Assignment, MaintenanceRecord


class CategorySerializer(serializers.ModelSerializer):
    equipment_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Category
        fields = '__all__'


class LocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Location
        fields = '__all__'


class EquipmentListSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    location_name = serializers.CharField(source='location.__str__', read_only=True, default='')
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    condition_display = serializers.CharField(source='get_condition_display', read_only=True)

    class Meta:
        model = Equipment
        fields = [
            'id', 'inventory_code', 'uuid', 'name', 'brand', 'model',
            'serial_number', 'status', 'status_display', 'condition',
            'condition_display', 'category', 'category_name',
            'location', 'location_name', 'assigned_to',
            'assigned_department', 'photo', 'qr_code', 'created_at'
        ]


class EquipmentDetailSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    location = LocationSerializer(read_only=True)

    class Meta:
        model = Equipment
        fields = '__all__'


class AssignmentSerializer(serializers.ModelSerializer):
    equipment_code = serializers.CharField(source='equipment.inventory_code', read_only=True)
    equipment_name = serializers.CharField(source='equipment.name', read_only=True)

    class Meta:
        model = Assignment
        fields = '__all__'
