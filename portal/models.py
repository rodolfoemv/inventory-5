from django.db import models


class PortalUser(models.Model):
    """Registro de usuarios del portal de autoservicio (sin cuenta del sistema)."""
    email       = models.EmailField(unique=True, verbose_name='Correo electrónico')
    name        = models.CharField(max_length=200, verbose_name='Nombre completo')
    department  = models.CharField(max_length=200, blank=True, verbose_name='Departamento')
    phone       = models.CharField(max_length=30,  blank=True, verbose_name='Teléfono')
    employee_id = models.CharField(max_length=64,  blank=True, verbose_name='No. Empleado')
    is_active   = models.BooleanField(default=True)
    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Usuario del Portal'
        verbose_name_plural = 'Usuarios del Portal'

    def __str__(self):
        return f"{self.name} <{self.email}>"


class PortalTicketRequest(models.Model):
    """Petición de soporte enviada desde el portal de autoservicio."""
    portal_user      = models.ForeignKey(PortalUser, on_delete=models.CASCADE, related_name='requests')
    equipment_serial = models.CharField(max_length=128, blank=True)
    equipment_code   = models.CharField(max_length=64,  blank=True)
    ticket = models.OneToOneField(
        'tickets.Ticket', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='portal_request'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Portal request by {self.portal_user} — {self.created_at:%Y-%m-%d}"
