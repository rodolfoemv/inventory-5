import io
import qrcode
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.core.files.base import ContentFile
from django.conf import settings

from .models import Equipment


@receiver(post_save, sender=Equipment)
def generate_qr_code(sender, instance, created, **kwargs):
    """Genera código QR automáticamente al crear/actualizar un equipo."""
    if not instance.qr_code or created:
        # URL del equipo para el QR
        base_url = settings.ALLOWED_HOSTS[0] if settings.ALLOWED_HOSTS else 'localhost'
        scheme = 'https' if not settings.DEBUG else 'http'
        qr_url = f"{scheme}://{base_url}/equipment/{instance.pk}/"

        # Generar QR
        qr = qrcode.QRCode(
            version=1, error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=10, border=4
        )
        qr.add_data(qr_url)
        qr.make(fit=True)

        img = qr.make_image(fill_color="black", back_color="white")

        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        buffer.seek(0)

        filename = f"qr_{instance.inventory_code}.png"
        # Usar update para evitar recursión del signal
        Equipment.objects.filter(pk=instance.pk).update(
            qr_code=f"qr_codes/{filename}"
        )
        # Guardar archivo físico
        instance.qr_code.save(filename, ContentFile(buffer.read()), save=False)
