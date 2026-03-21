from .models import Equipment


def global_context(request):
    """Contexto global para todas las plantillas."""
    context = {
        'app_name': 'Sistema de Control de Inventarios',
        'app_version': '2.0',
    }
    if request.user.is_authenticated:
        context['pending_maintenance'] = Equipment.objects.filter(
            status='maintenance'
        ).count()
    return context
