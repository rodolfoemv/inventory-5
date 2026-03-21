from rest_framework import viewsets, filters
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.db.models import Count, Sum
from django_filters.rest_framework import DjangoFilterBackend

from .models import Equipment, Category, Location, Assignment
from .serializers import (
    EquipmentListSerializer, EquipmentDetailSerializer,
    CategorySerializer, LocationSerializer, AssignmentSerializer
)


class EquipmentViewSet(viewsets.ModelViewSet):
    queryset = Equipment.objects.select_related('category', 'location').all()
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'condition', 'category', 'location']
    search_fields = ['inventory_code', 'name', 'serial_number', 'brand', 'model', 'assigned_to']
    ordering_fields = ['inventory_code', 'name', 'created_at', 'purchase_date']

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return EquipmentDetailSerializer
        return EquipmentListSerializer


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.annotate(equipment_count=Count('equipments')).all()
    serializer_class = CategorySerializer


class LocationViewSet(viewsets.ModelViewSet):
    queryset = Location.objects.all()
    serializer_class = LocationSerializer


class AssignmentViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Assignment.objects.select_related('equipment', 'location').all()
    serializer_class = AssignmentSerializer
    filterset_fields = ['equipment', 'assigned_to']


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def stats_view(request):
    """Estadísticas generales del inventario."""
    status_counts = dict(
        Equipment.objects.values_list('status').annotate(c=Count('id')).values_list('status', 'c')
    )
    total_value = Equipment.objects.aggregate(total=Sum('purchase_price'))['total'] or 0

    return Response({
        'total_equipment': Equipment.objects.count(),
        'status_counts': status_counts,
        'total_value': float(total_value),
        'categories': Category.objects.count(),
        'locations': Location.objects.count(),
        'active_assignments': Assignment.objects.filter(returned_date__isnull=True).count(),
    })
