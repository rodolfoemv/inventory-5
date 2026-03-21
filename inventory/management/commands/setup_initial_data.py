from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from inventory.models import Category, Location
from knowledge.models import KBCategory
from tickets.models import ServiceCatalog

User = get_user_model()

class Command(BaseCommand):
    help = 'Carga datos iniciales del sistema v3'

    def handle(self, *args, **options):
        categories = [
            ('Computadoras de escritorio','bi-pc-display'),('Laptops','bi-laptop'),
            ('Monitores','bi-display'),('Impresoras','bi-printer'),
            ('Teléfonos','bi-phone'),('Tablets','bi-tablet'),
            ('Servidores','bi-hdd-rack'),('Redes','bi-router'),
            ('Periféricos','bi-mouse'),('Mobiliario','bi-building'),
            ('Software/Licencias','bi-file-code'),('Otros','bi-box'),
        ]
        for n, i in categories:
            Category.objects.get_or_create(name=n, defaults={'icon': i})
        self.stdout.write(self.style.SUCCESS(f'  ✓ {len(categories)} categorías'))

        locations = [
            ('Oficina Principal','Principal','1','Sala 101'),
            ('Almacén','Principal','PB','Almacén'),
            ('Sala de Juntas','Principal','2','Sala 201'),
            ('Soporte Técnico','Principal','1','Sala 102'),
            ('Dirección General','Principal','3','Sala 301'),
        ]
        for n, b, f, r in locations:
            Location.objects.get_or_create(name=n, defaults={'building':b,'floor':f,'room':r})
        self.stdout.write(self.style.SUCCESS(f'  ✓ {len(locations)} ubicaciones'))

        kb_categories = [
            ('Fallas de Hardware','bi-cpu',1),
            ('Problemas de Software','bi-bug',2),
            ('Red y Conectividad','bi-wifi',3),
            ('Impresoras','bi-printer',4),
            ('Correo Electrónico','bi-envelope',5),
        ]
        for n, i, o in kb_categories:
            KBCategory.objects.get_or_create(name=n, defaults={'icon': i, 'order': o})
        self.stdout.write(self.style.SUCCESS(f'  ✓ {len(kb_categories)} categorías KB'))

        services = [
            ('Reparación de Hardware', 'Hardware', 'wrench', 8, 8, 'high', True),
            ('Instalación de Software', 'Software', 'download', 4, 8, 'medium', False),
            ('Configuración de Red', 'Red', 'wifi', 4, 8, 'medium', False),
            ('Soporte de Impresora', 'Impresoras', 'printer', 4, 24, 'low', True),
            ('Problema de Correo', 'Correo', 'envelope', 2, 4, 'high', False),
            ('Permisos de Acceso', 'Seguridad', 'shield-lock', 2, 4, 'high', False),
            ('Mantenimiento Preventivo', 'Mantenimiento', 'tools', 24, 48, 'low', True),
            ('Respaldo de Datos', 'Software', 'database', 4, 24, 'medium', False),
            ('Otro', 'General', 'question-circle', 8, 24, 'medium', False),
        ]
        for i, (n, cat, icon, est, sla, pri, req_eq) in enumerate(services):
            ServiceCatalog.objects.get_or_create(
                name=n, defaults={'category': cat, 'icon': icon, 'estimated_hours': est,
                    'sla_hours': sla, 'default_priority': pri, 'requires_equipment': req_eq, 'sort_order': i}
            )
        self.stdout.write(self.style.SUCCESS(f'  ✓ {len(services)} servicios de soporte'))

        if not User.objects.filter(is_superuser=True).exists():
            User.objects.create_superuser(
                username='admin', email='admin@inventario.local', password='admin123',
                first_name='Rodolfo', last_name='Manriquez', role='admin'
            )
            self.stdout.write(self.style.SUCCESS('  ✓ Superusuario: admin / admin123'))
            self.stdout.write(self.style.WARNING('  ⚠ CAMBIA LA CONTRASEÑA EN PRODUCCIÓN'))

        self.stdout.write(self.style.SUCCESS('\n✅ Sistema v3 inicializado'))
