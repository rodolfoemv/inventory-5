from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.http import JsonResponse

from inventory.models import Equipment
from tickets.models import Ticket, ServiceCatalog
from .models import PortalUser, PortalTicketRequest


FAULT_OPTIONS = [
    {'key': 'hardware_failure',   'icon': 'bi-cpu',              'label': 'Falla de Hardware',     'desc': 'El equipo no enciende, componentes físicos dañados'},
    {'key': 'software_issue',     'icon': 'bi-bug',              'label': 'Problema de Software',   'desc': 'Aplicaciones que no funcionan, sistema lento, errores'},
    {'key': 'network',            'icon': 'bi-wifi-off',          'label': 'Sin Red / Internet',     'desc': 'No conecta a red, WiFi sin señal, acceso lento'},
    {'key': 'printer',            'icon': 'bi-printer',           'label': 'Problema de Impresora',  'desc': 'No imprime, atascos de papel, calidad de impresión'},
    {'key': 'email',              'icon': 'bi-envelope-x',        'label': 'Correo Electrónico',     'desc': 'No envía/recibe correos, cuenta bloqueada'},
    {'key': 'access_permissions', 'icon': 'bi-shield-exclamation','label': 'Permisos / Acceso',     'desc': 'Contraseña olvidada, sin acceso a sistemas o carpetas'},
    {'key': 'installation',       'icon': 'bi-download',          'label': 'Instalación de SW',     'desc': 'Necesito instalar o actualizar un programa'},
    {'key': 'other',              'icon': 'bi-question-circle',   'label': 'Otro Problema',          'desc': 'Descripción libre de la falla'},
]


def portal_home(request):
    if request.method == 'POST':
        email       = request.POST.get('email', '').strip().lower()
        name        = request.POST.get('name', '').strip()
        department  = request.POST.get('department', '').strip()
        phone       = request.POST.get('phone', '').strip()
        employee_id = request.POST.get('employee_id', '').strip()
        if not email or not name:
            messages.error(request, 'El correo y el nombre son requeridos.')
            return render(request, 'portal/home.html')
        portal_user, created = PortalUser.objects.update_or_create(
            email=email,
            defaults={'name': name, 'department': department, 'phone': phone, 'employee_id': employee_id},
        )
        request.session['portal_user_id']   = portal_user.pk
        request.session['portal_user_name'] = portal_user.name
        messages.success(request, f'{"Bienvenido de vuelta" if not created else "Registro exitoso"}, {portal_user.name}.')
        return redirect('portal:find')
    return render(request, 'portal/home.html')


def portal_find(request):
    portal_user_id = request.session.get('portal_user_id')
    if not portal_user_id:
        messages.warning(request, 'Primero ingresa tus datos.')
        return redirect('portal:home')
    portal_user = get_object_or_404(PortalUser, pk=portal_user_id)
    error = None
    if request.method == 'POST':
        search_type = request.POST.get('search_type', 'serial')
        search_val  = request.POST.get('search_value', '').strip()
        if not search_val:
            error = 'Ingresa el número de serie o código de inventario.'
        else:
            from django.db.models import Q
            if search_type in ('serial', 'qr'):
                equipment = Equipment.objects.filter(serial_number__iexact=search_val).first()
            else:
                equipment = Equipment.objects.filter(inventory_code__iexact=search_val).first()
            if not equipment:
                equipment = Equipment.objects.filter(
                    Q(serial_number__icontains=search_val) | Q(inventory_code__icontains=search_val)
                ).first()
            if equipment:
                return redirect('portal:report', equipment_pk=equipment.pk)
            else:
                error = f'No se encontró ningún equipo con: "{search_val}".'
    return render(request, 'portal/find.html', {'portal_user': portal_user, 'error': error})


def portal_report(request, equipment_pk):
    portal_user_id = request.session.get('portal_user_id')
    if not portal_user_id:
        return redirect('portal:home')
    portal_user = get_object_or_404(PortalUser, pk=portal_user_id)
    equipment   = get_object_or_404(Equipment.objects.select_related('category', 'location'), pk=equipment_pk)
    if request.method == 'POST':
        fault_key   = request.POST.get('fault_key', 'other')
        description = request.POST.get('description', '').strip()
        priority    = request.POST.get('priority', 'medium')
        if not description:
            messages.error(request, 'Describe brevemente el problema.')
            return render(request, 'portal/report.html', {
                'portal_user': portal_user, 'equipment': equipment, 'fault_options': FAULT_OPTIONS,
            })
        fault_label = next((f['label'] for f in FAULT_OPTIONS if f['key'] == fault_key), 'Otro Problema')
        from django.contrib.auth import get_user_model
        User = get_user_model()
        portal_system_user = (
            User.objects.filter(role='admin', is_active=True).first() or
            User.objects.filter(is_superuser=True).first()
        )
        service = ServiceCatalog.objects.filter(
            category__icontains=fault_key.split('_')[0], is_active=True
        ).first()
        ticket = Ticket.objects.create(
            title=f'[Portal] {fault_label} — {equipment.inventory_code}',
            description=(
                f'**Solicitud desde Portal de Autoservicio**\n\n'
                f'**Usuario:** {portal_user.name}\n'
                f'**Correo:** {portal_user.email}\n'
                f'**Departamento:** {portal_user.department or "N/A"}\n'
                f'**Teléfono:** {portal_user.phone or "N/A"}\n'
                f'**No. Empleado:** {portal_user.employee_id or "N/A"}\n\n'
                f'**Equipo:** {equipment.inventory_code} — {equipment.brand} {equipment.model}\n'
                f'**No. Serie:** {equipment.serial_number}\n'
                f'**Tipo de Falla:** {fault_label}\n\n'
                f'**Descripción:**\n{description}'
            ),
            category=fault_key, priority=priority, equipment=equipment,
            requester=portal_system_user, service_catalog=service,
            sla_hours=service.sla_hours if service else 24,
        )
        PortalTicketRequest.objects.create(
            portal_user=portal_user,
            equipment_serial=equipment.serial_number,
            equipment_code=equipment.inventory_code,
            ticket=ticket,
        )
        return redirect('portal:success', ticket_pk=ticket.pk)
    return render(request, 'portal/report.html', {
        'portal_user': portal_user, 'equipment': equipment, 'fault_options': FAULT_OPTIONS,
        'priority_choices': [
            ('low',      'Baja — puedo seguir trabajando'),
            ('medium',   'Media — me dificulta trabajar'),
            ('high',     'Alta — no puedo trabajar'),
            ('critical', 'Crítica — afecta a varios usuarios'),
        ],
    })


def portal_success(request, ticket_pk):
    ticket = get_object_or_404(Ticket, pk=ticket_pk)
    portal_user = None
    portal_user_id = request.session.get('portal_user_id')
    if portal_user_id:
        portal_user = PortalUser.objects.filter(pk=portal_user_id).first()
    request.session.pop('portal_user_id', None)
    request.session.pop('portal_user_name', None)
    return render(request, 'portal/success.html', {'ticket': ticket, 'portal_user': portal_user})


def portal_api_search(request):
    q = request.GET.get('q', '').strip()
    if len(q) < 2:
        return JsonResponse({'results': []})
    from django.db.models import Q
    results = Equipment.objects.filter(
        Q(serial_number__icontains=q) | Q(inventory_code__icontains=q)
    ).values('pk', 'inventory_code', 'serial_number', 'brand', 'model')[:8]
    return JsonResponse({'results': list(results)})
