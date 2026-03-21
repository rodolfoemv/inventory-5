from django.db import models
from django.urls import reverse
import qrcode, io, base64


class VLAN(models.Model):
    """Definición de una VLAN en la red."""
    vlan_id     = models.PositiveIntegerField(unique=True, verbose_name='ID de VLAN')
    name        = models.CharField(max_length=100, verbose_name='Nombre')
    subnet      = models.CharField(max_length=50, blank=True, verbose_name='Subred (ej. 192.168.10.0/24)')
    gateway     = models.CharField(max_length=50, blank=True, verbose_name='Gateway')
    description = models.TextField(blank=True, verbose_name='Descripción / Propósito')
    color       = models.CharField(max_length=7, default='#0d9488', verbose_name='Color identificador')
    is_active   = models.BooleanField(default=True)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['vlan_id']
        verbose_name = 'VLAN'
        verbose_name_plural = 'VLANs'

    def __str__(self):
        return f'VLAN {self.vlan_id} — {self.name}'

    @property
    def port_count(self):
        return self.port_assignments.count()


class Switch(models.Model):
    """Switch de red administrado."""

    class Status(models.TextChoices):
        ACTIVE   = 'active',   'Activo'
        INACTIVE = 'inactive', 'Inactivo'
        FAULT    = 'fault',    'Con Falla'
        MAINTENANCE = 'maintenance', 'Mantenimiento'

    # Identificación
    name         = models.CharField(max_length=100, verbose_name='Nombre del Switch')
    hostname     = models.CharField(max_length=100, blank=True, verbose_name='Hostname')
    ip_address   = models.GenericIPAddressField(verbose_name='Dirección IP de Gestión')
    mac_address  = models.CharField(max_length=17, blank=True, verbose_name='MAC Address')
    serial_number= models.CharField(max_length=100, blank=True, verbose_name='Número de Serie')

    # Modelo
    brand        = models.CharField(max_length=100, default='TP-Link', verbose_name='Marca')
    model        = models.CharField(max_length=100, default='TL-SG2428P', verbose_name='Modelo')
    firmware     = models.CharField(max_length=50, blank=True, verbose_name='Versión Firmware')
    total_ports  = models.PositiveIntegerField(default=24, verbose_name='Total Puertos Cobre')
    total_sfp    = models.PositiveIntegerField(default=4,  verbose_name='Total Puertos SFP')

    # Ubicación
    location     = models.CharField(max_length=200, verbose_name='Ubicación general')
    building     = models.CharField(max_length=100, blank=True, verbose_name='Edificio')
    floor        = models.CharField(max_length=50,  blank=True, verbose_name='Piso')
    rack         = models.CharField(max_length=50,  blank=True, verbose_name='Rack / Gabinete')
    rack_unit    = models.CharField(max_length=20,  blank=True, verbose_name='Unidad de Rack (U)')

    # Credenciales SSH
    ssh_username = models.CharField(max_length=64, blank=True, default='admin', verbose_name='Usuario SSH')
    ssh_password = models.CharField(max_length=128, blank=True, verbose_name='Contraseña SSH')
    ssh_port     = models.PositiveIntegerField(default=22, verbose_name='Puerto SSH')
    last_sync    = models.DateTimeField(null=True, blank=True, verbose_name='Última sincronización')
    sync_status  = models.CharField(max_length=20, blank=True, verbose_name='Estado sync')
    sync_log     = models.TextField(blank=True, verbose_name='Log de sincronización')

    # Estado y notas
    status       = models.CharField(max_length=20, choices=Status.choices,
                                    default=Status.ACTIVE, db_index=True)
    notes        = models.TextField(blank=True, verbose_name='Notas')
    installed_at = models.DateField(null=True, blank=True, verbose_name='Fecha de Instalación')
    created_at   = models.DateTimeField(auto_now_add=True)
    updated_at   = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Switch'
        verbose_name_plural = 'Switches'

    def __str__(self):
        return f'{self.name} ({self.ip_address})'

    def get_absolute_url(self):
        return reverse('network:switch_detail', kwargs={'pk': self.pk})

    @property
    def status_color(self):
        return {
            'active': 'success', 'inactive': 'secondary',
            'fault': 'danger', 'maintenance': 'warning',
        }.get(self.status, 'secondary')

    @property
    def used_ports(self):
        return self.ports.filter(is_active=True).count()

    @property
    def free_ports(self):
        return self.ports.filter(is_active=False).count()

    def generate_qr_base64(self, request=None):
        """Genera QR con la URL del detalle del switch."""
        if request:
            url = request.build_absolute_uri(self.get_absolute_url())
        else:
            url = f'/network/switches/{self.pk}/'
        qr = qrcode.QRCode(version=1, box_size=6, border=2)
        qr.add_data(url)
        qr.make(fit=True)
        img = qr.make_image(fill_color='black', back_color='white')
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        return base64.b64encode(buffer.getvalue()).decode()

    def initialize_ports(self):
        """Crea automáticamente los puertos al registrar el switch."""
        for i in range(1, self.total_ports + 1):
            SwitchPort.objects.get_or_create(
                switch=self, port_number=i,
                defaults={'port_type': 'copper', 'description': f'Puerto {i}'}
            )
        for i in range(1, self.total_sfp + 1):
            SwitchPort.objects.get_or_create(
                switch=self, port_number=self.total_ports + i,
                defaults={'port_type': 'sfp', 'description': f'SFP {i}'}
            )


class SwitchPort(models.Model):
    """Puerto individual de un switch."""

    class PortType(models.TextChoices):
        COPPER = 'copper', 'Cobre (RJ45)'
        SFP    = 'sfp',    'SFP'
        SFP_PLUS = 'sfp+', 'SFP+'

    class Mode(models.TextChoices):
        ACCESS = 'access', 'Access'
        TRUNK  = 'trunk',  'Trunk'
        HYBRID = 'hybrid', 'Hybrid'

    switch       = models.ForeignKey(Switch, on_delete=models.CASCADE, related_name='ports')
    port_number  = models.PositiveIntegerField(verbose_name='Número de Puerto')
    port_type    = models.CharField(max_length=10, choices=PortType.choices, default='copper')
    mode         = models.CharField(max_length=10, choices=Mode.choices, default='access')
    description  = models.CharField(max_length=200, blank=True, verbose_name='Descripción / Dispositivo conectado')
    connected_device = models.CharField(max_length=200, blank=True, verbose_name='Equipo conectado')
    connected_mac    = models.CharField(max_length=17,  blank=True, verbose_name='MAC del equipo')
    speed        = models.CharField(max_length=20, blank=True, default='', verbose_name='Velocidad')
    duplex       = models.CharField(max_length=20, blank=True, default='', verbose_name='Dúplex')
    flowctrl     = models.CharField(max_length=20, blank=True, default='', verbose_name='Control de flujo')
    medium       = models.CharField(max_length=20, blank=True, default='', verbose_name='Medio (Copper/Fiber)')
    is_active    = models.BooleanField(default=False, verbose_name='Puerto en uso')
    is_uplink    = models.BooleanField(default=False, verbose_name='Es enlace uplink')
    native_vlan  = models.ForeignKey('VLAN', on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name='native_ports', verbose_name='VLAN Nativa (trunk)')
    notes        = models.TextField(blank=True)

    class Meta:
        ordering = ['switch', 'port_number']
        unique_together = ['switch', 'port_number']
        verbose_name = 'Puerto de Switch'
        verbose_name_plural = 'Puertos de Switch'

    def __str__(self):
        ptype = 'SFP' if self.port_type in ('sfp', 'sfp+') else 'Gi'
        return f'{self.switch.name} — {ptype}{self.port_number}'

    @property
    def port_label(self):
        if self.port_type in ('sfp', 'sfp+'):
            sfp_num = self.port_number - self.switch.total_ports
            return f'SFP{sfp_num}'
        return f'Gi{self.port_number}'

    @property
    def vlans(self):
        return VLAN.objects.filter(port_assignments__port=self)

    @property
    def status_color(self):
        if not self.is_active:
            return 'secondary'
        if self.mode == 'trunk':
            return 'primary'
        if self.mode == 'access':
            return 'success'
        return 'info'


class PortVLANAssignment(models.Model):
    """Asignación de una VLAN a un puerto."""
    port      = models.ForeignKey(SwitchPort, on_delete=models.CASCADE, related_name='vlan_assignments')
    vlan      = models.ForeignKey(VLAN, on_delete=models.CASCADE, related_name='port_assignments')
    is_tagged = models.BooleanField(default=False, verbose_name='Tagged (trunk)')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['port', 'vlan']
        verbose_name = 'Asignación VLAN-Puerto'
        verbose_name_plural = 'Asignaciones VLAN-Puerto'

    def __str__(self):
        tag = 'Tagged' if self.is_tagged else 'Untagged'
        return f'{self.port} → VLAN {self.vlan.vlan_id} ({tag})'
