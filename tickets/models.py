from django.db import models
from django.conf import settings
from django.utils import timezone
from inventory.models import Equipment

class Ticket(models.Model):
    """Matches support_tickets from original schema."""
    class Priority(models.TextChoices):
        CRITICAL = 'critical', 'Crítica'
        HIGH = 'high', 'Alta'
        MEDIUM = 'medium', 'Media'
        LOW = 'low', 'Baja'

    class Status(models.TextChoices):
        OPEN = 'open', 'Abierto'
        ASSIGNED = 'assigned', 'Asignado'
        IN_PROGRESS = 'in_progress', 'En Progreso'
        WAITING_USER = 'waiting_user', 'Esperando Usuario'
        WAITING_PARTS = 'waiting_parts', 'Esperando Partes'
        RESOLVED = 'resolved', 'Resuelto'
        CLOSED = 'closed', 'Cerrado'
        CANCELLED = 'cancelled', 'Cancelado'

    class Category(models.TextChoices):
        HARDWARE = 'hardware_failure', 'Falla de Hardware'
        SOFTWARE = 'software_issue', 'Problema de Software'
        NETWORK = 'network', 'Red'
        PRINTER = 'printer', 'Impresora'
        EMAIL = 'email', 'Correo'
        ACCESS = 'access_permissions', 'Permisos de Acceso'
        INSTALLATION = 'installation', 'Instalación'
        MAINTENANCE = 'maintenance', 'Mantenimiento'
        OTHER = 'other', 'Otro'

    number = models.CharField(max_length=32, unique=True, editable=False)
    title = models.CharField(max_length=256)
    description = models.TextField()
    category = models.CharField(max_length=30, choices=Category.choices, default=Category.OTHER)
    priority = models.CharField(max_length=20, choices=Priority.choices, default=Priority.MEDIUM)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN, db_index=True)
    equipment = models.ForeignKey(Equipment, on_delete=models.SET_NULL, null=True, blank=True, related_name='tickets')
    requester = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='tickets_created')
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='tickets_assigned')
    assigned_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    resolution = models.TextField(blank=True)
    sla_hours = models.IntegerField(default=24)
    sla_deadline = models.DateTimeField(null=True, blank=True)
    sla_breached = models.BooleanField(default=False)
    satisfaction_rating = models.IntegerField(null=True, blank=True, choices=[(i,str(i)) for i in range(1,6)])
    satisfaction_comment = models.TextField(blank=True)
    photo_url = models.TextField(blank=True)
    service_catalog = models.ForeignKey('ServiceCatalog', on_delete=models.SET_NULL, null=True, blank=True, related_name='tickets')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self): return f"#{self.number} - {self.title}"

    def save(self, *args, **kwargs):
        if not self.number:
            last = Ticket.objects.order_by('-id').first()
            num = (last.id + 1) if last else 1
            self.number = f"TKT-{num:05d}"
        if not self.sla_deadline:
            hours = self.sla_hours or {'critical':4,'high':8,'medium':24,'low':72}.get(self.priority, 24)
            self.sla_deadline = timezone.now() + timezone.timedelta(hours=hours)
        super().save(*args, **kwargs)

    @property
    def is_sla_breached(self):
        if self.status in ('resolved','closed','cancelled'): return False
        if self.sla_deadline: return timezone.now() > self.sla_deadline
        return False

    @property
    def priority_color(self):
        return {'critical':'danger','high':'warning','medium':'info','low':'secondary'}.get(self.priority,'secondary')

    @property
    def status_color(self):
        return {'open':'primary','assigned':'info','in_progress':'warning','waiting_user':'purple',
                'waiting_parts':'orange','resolved':'success','closed':'secondary','cancelled':'dark'}.get(self.status,'secondary')

    @property
    def resolution_time_hours(self):
        if self.resolved_at:
            delta = self.resolved_at - self.created_at
            return round(delta.total_seconds() / 3600, 1)
        return None


class TicketComment(models.Model):
    """Matches ticket_comments from original."""
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    content = models.TextField()
    is_internal = models.BooleanField(default=False, help_text='Solo visible para ingenieros/admins')
    is_status_change = models.BooleanField(default=False)
    previous_status = models.CharField(max_length=32, blank=True)
    new_status = models.CharField(max_length=32, blank=True)
    photo_url = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['created_at']


class TicketStatusHistory(models.Model):
    """Audit trail of all status changes - matches ticket_status_history."""
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name='status_history')
    previous_status = models.CharField(max_length=32)
    new_status = models.CharField(max_length=32)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-created_at']


class ServiceCatalog(models.Model):
    """Configurable service types - matches service_catalog from original."""
    name = models.CharField(max_length=256)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=128)
    icon = models.CharField(max_length=64, default='wrench')
    estimated_hours = models.IntegerField(default=24)
    sla_hours = models.IntegerField(default=24)
    default_priority = models.CharField(max_length=20, choices=Ticket.Priority.choices, default='medium')
    is_active = models.BooleanField(default=True)
    sort_order = models.IntegerField(default=0)
    requires_equipment = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ['sort_order', 'name']
    def __str__(self): return self.name


class TechnicianSpecialty(models.Model):
    """Links technicians to service types - matches technician_specialties."""
    class Level(models.TextChoices):
        JUNIOR = 'junior', 'Junior'
        INTERMEDIATE = 'intermediate', 'Intermedio'
        SENIOR = 'senior', 'Senior'
        EXPERT = 'expert', 'Experto'

    technician = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='specialties')
    service_catalog = models.ForeignKey(ServiceCatalog, on_delete=models.CASCADE, related_name='specialists')
    proficiency_level = models.CharField(max_length=20, choices=Level.choices, default=Level.INTERMEDIATE)
    is_available = models.BooleanField(default=True)
    max_concurrent_tickets = models.IntegerField(default=5)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        unique_together = ['technician', 'service_catalog']
    def __str__(self): return f"{self.technician} - {self.service_catalog}"
