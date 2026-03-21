from django.db import models
from django.conf import settings
from inventory.models import Equipment

class MaintenanceRecord(models.Model):
    """Matches scheduled_maintenance from original schema."""
    class Type(models.TextChoices):
        PREVENTIVE = 'preventive', 'Preventivo'
        CORRECTIVE = 'corrective', 'Correctivo'
        CLEANING = 'cleaning', 'Limpieza'
        SOFTWARE = 'software_update', 'Actualización SW'
        HARDWARE = 'hardware_upgrade', 'Mejora HW'
        INSPECTION = 'inspection', 'Inspección'
        OTHER = 'other', 'Otro'

    class Status(models.TextChoices):
        PENDING = 'pending', 'Pendiente'
        IN_PROGRESS = 'in_progress', 'En Progreso'
        COMPLETED = 'completed', 'Completado'
        CANCELLED = 'cancelled', 'Cancelado'

    class Recurrence(models.TextChoices):
        NONE = 'none', 'Una vez'
        WEEKLY = 'weekly', 'Semanal'
        MONTHLY = 'monthly', 'Mensual'
        QUARTERLY = 'quarterly', 'Trimestral'
        YEARLY = 'yearly', 'Anual'

    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name='maintenance_records')
    maintenance_type = models.CharField(max_length=20, choices=Type.choices, default=Type.PREVENTIVE)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    title = models.CharField(max_length=256)
    description = models.TextField(blank=True)
    cost = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    performed_by = models.CharField(max_length=200, blank=True)
    scheduled_date = models.DateField()
    reminder_days_before = models.IntegerField(default=7)
    reminder_sent = models.BooleanField(default=False)
    completed_date = models.DateField(null=True, blank=True)
    completion_notes = models.TextField(blank=True)
    recurrence_pattern = models.CharField(max_length=20, choices=Recurrence.choices, default=Recurrence.NONE)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='maintenance_created')
    completed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='maintenance_completed')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-scheduled_date']

    def __str__(self):
        return f"{self.equipment.inventory_code} - {self.title}"

    @property
    def type_color(self):
        return {'preventive':'info','corrective':'danger','cleaning':'success','software_update':'purple',
                'hardware_upgrade':'warning','inspection':'primary','other':'secondary'}.get(self.maintenance_type,'secondary')

    @property
    def is_overdue(self):
        from datetime import date
        return self.status == 'pending' and self.scheduled_date < date.today()
