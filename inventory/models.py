import uuid
from django.db import models
from django.conf import settings
from django.urls import reverse

class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        abstract = True

class Category(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, default='bi-folder')
    class Meta:
        ordering = ['name']
        verbose_name_plural = 'Categories'
    def __str__(self): return self.name
    @property
    def equipment_count(self): return self.equipments.count()

class Location(TimeStampedModel):
    name = models.CharField(max_length=256, unique=True)
    building = models.CharField(max_length=100, blank=True)
    floor = models.CharField(max_length=50, blank=True)
    room = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    class Meta:
        ordering = ['name']
    def __str__(self):
        parts = [self.name]
        if self.building: parts.append(f"Ed. {self.building}")
        if self.floor: parts.append(f"P{self.floor}")
        return ' - '.join(parts)

class Supplier(TimeStampedModel):
    name = models.CharField(max_length=200)
    contact_person = models.CharField(max_length=150, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    class Meta:
        ordering = ['name']
    def __str__(self): return self.name

class Equipment(TimeStampedModel):
    """Matches original equipment table exactly."""
    class Status(models.TextChoices):
        AVAILABLE = 'available', 'Disponible'
        ASSIGNED = 'assigned', 'Asignado'
        MAINTENANCE = 'maintenance', 'En mantenimiento'
        RETIRED = 'retired', 'Retirado'

    class Condition(models.TextChoices):
        NEW = 'new', 'Nuevo'
        GOOD = 'good', 'Bueno'
        FAIR = 'fair', 'Regular'
        POOR = 'poor', 'Malo'
        DAMAGED = 'damaged', 'Dañado'

    inventory_code = models.CharField(max_length=64, unique=True, db_index=True, verbose_name='No. Inventario')
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    name = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='equipments', null=True, blank=True)
    brand = models.CharField(max_length=128, verbose_name='Marca')
    model = models.CharField(max_length=128, verbose_name='Modelo')
    serial_number = models.CharField(max_length=128, unique=True, db_index=True, verbose_name='No. Serie')
    specifications = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.AVAILABLE, db_index=True)
    condition = models.CharField(max_length=20, choices=Condition.choices, default=Condition.NEW, blank=True)
    location = models.ForeignKey(Location, on_delete=models.SET_NULL, null=True, blank=True, related_name='equipments')
    location_text = models.CharField(max_length=256, blank=True, verbose_name='Ubicación')
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_equipment')
    assigned_department = models.CharField(max_length=200, blank=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.SET_NULL, null=True, blank=True, related_name='equipments')
    purchase_date = models.DateField(null=True, blank=True)
    purchase_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    warranty_expiry = models.DateField(null=True, blank=True)
    invoice_number = models.CharField(max_length=100, blank=True)
    photo     = models.ImageField(upload_to='photos/equipment/%Y/%m/', blank=True, null=True, verbose_name='Foto Frontal')
    photo_back = models.ImageField(upload_to='photos/equipment/%Y/%m/', blank=True, null=True, verbose_name='Foto Trasera')
    photo_side = models.ImageField(upload_to='photos/equipment/%Y/%m/', blank=True, null=True, verbose_name='Foto Lateral/Completo')
    photo_url = models.TextField(blank=True, help_text='URL de foto en S3/MinIO')
    qr_code = models.ImageField(upload_to='qr_codes/', blank=True, null=True)
    qr_code_url = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    detected_hardware_info = models.TextField(blank=True, help_text='Info de hardware detectada del cliente')
    last_verified_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='created_equipments')

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['status']), models.Index(fields=['inventory_code'])]

    def __str__(self): return f"{self.inventory_code} - {self.brand} {self.model}"
    def get_absolute_url(self): return reverse('inventory:equipment_detail', kwargs={'pk': self.pk})

    @property
    def status_color(self):
        return {'available':'success','assigned':'primary','maintenance':'warning','retired':'secondary'}.get(self.status,'secondary')

    @property
    def condition_color(self):
        return {'new':'success','good':'info','fair':'warning','poor':'danger','damaged':'dark'}.get(self.condition,'secondary')

    @property
    def display_name(self):
        return self.name or f"{self.brand} {self.model}"

class EquipmentPhoto(TimeStampedModel):
    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name='additional_photos')
    photo = models.ImageField(upload_to='photos/equipment/%Y/%m/')
    caption = models.CharField(max_length=200, blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    class Meta:
        ordering = ['-created_at']

class Assignment(TimeStampedModel):
    """Matches assignment_history from original."""
    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name='assignments')
    previous_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='previous_assignments')
    new_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='new_assignments')
    assigned_to_name = models.CharField(max_length=200, blank=True)
    department = models.CharField(max_length=200, blank=True)
    location = models.ForeignKey(Location, on_delete=models.SET_NULL, null=True, blank=True)
    reason = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='assignments_made')
    assigned_date = models.DateTimeField(auto_now_add=True)
    returned_date = models.DateTimeField(null=True, blank=True)
    client_info = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-assigned_date']

    def __str__(self): return f"{self.equipment.inventory_code} → {self.assigned_to_name or self.new_user}"

    @property
    def is_active(self): return self.returned_date is None
    


# ─────────────────────────────────────────────────────────────────────────────
# Módulo de Correcciones — agregado por update_v31.py
# ─────────────────────────────────────────────────────────────────────────────

CORRECTABLE_FIELDS = [
    ('inventory_code',      'Número de Inventario'),
    ('name',                'Nombre'),
    ('brand',               'Marca'),
    ('model',               'Modelo'),
    ('serial_number',       'Número de Serie'),
    ('status',              'Estado'),
    ('condition',           'Condición'),
    ('location_text',       'Ubicación (texto)'),
    ('assigned_department', 'Departamento Asignado'),
    ('purchase_date',       'Fecha de Compra'),
    ('purchase_price',      'Precio de Compra'),
    ('warranty_expiry',     'Vencimiento Garantía'),
    ('invoice_number',      'Número de Factura'),
    ('notes',               'Notas'),
]


class EquipmentCorrection(TimeStampedModel):
    """Solicitudes de corrección de datos de un equipo."""

    class Status(models.TextChoices):
        PENDING   = 'pending',   'Pendiente'
        IN_REVIEW = 'in_review', 'En Revisión'
        APPROVED  = 'approved',  'Aprobada'
        REJECTED  = 'rejected',  'Rechazada'

    equipment      = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name='corrections')
    requested_by   = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                       null=True, related_name='corrections_requested')
    reviewed_by    = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                       null=True, blank=True, related_name='corrections_reviewed')
    field_name     = models.CharField(max_length=64, choices=CORRECTABLE_FIELDS,
                                      verbose_name='Campo a corregir')
    original_value = models.TextField(blank=True, verbose_name='Valor actual')
    corrected_value= models.TextField(verbose_name='Valor correcto')
    reason         = models.TextField(verbose_name='Motivo de corrección')
    status         = models.CharField(max_length=20, choices=Status.choices,
                                      default=Status.PENDING, db_index=True)
    review_notes   = models.TextField(blank=True, verbose_name='Notas de revisión')
    reviewed_at    = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Corrección de Equipo'
        verbose_name_plural = 'Correcciones de Equipos'

    def __str__(self):
        return f"Corrección #{self.pk} — {self.equipment.inventory_code} ({self.field_name})"

    @property
    def status_color(self):
        return {'pending':'warning','in_review':'info','approved':'success','rejected':'danger'}.get(self.status,'secondary')


# ─────────────────────────────────────────────────────────────────────────────
# Generación automática de QR para equipos
# ─────────────────────────────────────────────────────────────────────────────
def generate_equipment_qr(equipment, request=None):
    """Genera y guarda el QR del equipo como imagen en media/qr_codes/."""
    try:
        import qrcode, io
        from django.core.files.base import ContentFile
        # URL que codificará el QR — apunta a la vista pública
        url = f'/inventory/equipment/{equipment.pk}/qr/'
        if request:
            url = request.build_absolute_uri(url)
        qr = qrcode.QRCode(version=1, box_size=8, border=3)
        qr.add_data(url)
        qr.make(fit=True)
        img    = qr.make_image(fill_color='black', back_color='white')
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        filename = f'qr_{equipment.inventory_code}.png'
        equipment.qr_code.save(filename, ContentFile(buffer.getvalue()), save=True)
        return True
    except Exception as e:
        return False


from django.db.models.signals import post_save
from django.dispatch import receiver

@receiver(post_save, sender=Equipment)
def auto_generate_qr(sender, instance, created, **kwargs):
    """Genera el QR automáticamente al crear un equipo nuevo sin QR."""
    if created and not instance.qr_code:
        generate_equipment_qr(instance)
