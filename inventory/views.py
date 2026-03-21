import json
from datetime import timedelta
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q, Count, Sum
from django.http import JsonResponse
from django.utils import timezone
from accounts.decorators import captura_required, admin_required, corrector_required
from accounts.models import AuditLog, Activity, log_activity, get_client_ip, HardwareDetectionLog
from .models import Equipment, EquipmentPhoto, Assignment, Category, Location, Supplier
from .forms import EquipmentForm, EquipmentSearchForm, AssignmentForm, CategoryForm, LocationForm, SupplierForm

@login_required
def dashboard(request):
    from django.db.models import Count, Sum, Q as Q2
    stats = {
        'total':       Equipment.objects.count(),
        'available':   Equipment.objects.filter(status='available').count(),
        'assigned':    Equipment.objects.filter(status='assigned').count(),
        'maintenance': Equipment.objects.filter(status='maintenance').count(),
        'active_users': request.user.__class__.objects.filter(
            is_active=True,
            last_activity__gte=timezone.now()-timedelta(days=30)
        ).count(),
        'total_users': request.user.__class__.objects.filter(is_active=True).count(),
    }
    total_value = Equipment.objects.aggregate(total=Sum('purchase_price'))['total'] or 0
    by_status   = list(Equipment.objects.values('status').annotate(count=Count('id')).order_by('status'))

    # Desglose por categoría
    categories_data = list(
        Category.objects
        .annotate(
            total       = Count('equipments'),
            available   = Count('equipments', filter=Q(equipments__status='available')),
            assigned    = Count('equipments', filter=Q(equipments__status='assigned')),
            maintenance = Count('equipments', filter=Q(equipments__status='maintenance')),
        )
        .filter(total__gt=0)
        .order_by('-total')
    )

    recent_activity = Activity.objects.all()[:15]
    warranty_alert  = Equipment.objects.filter(
        warranty_expiry__isnull=False,
        warranty_expiry__lte=timezone.now().date() + timedelta(days=30),
        warranty_expiry__gte=timezone.now().date(),
    ).order_by('warranty_expiry')[:5]

    pending_corrections = 0
    if getattr(request.user, 'is_admin_role', False) or getattr(request.user, 'role', '') == 'corrector':
        from .models import EquipmentCorrection
        pending_corrections = EquipmentCorrection.objects.filter(status='pending').count()

    return render(request, 'inventory/dashboard.html', {
        'stats': stats,
        'total_value': total_value,
        'by_status': by_status,
        'categories_data': categories_data,
        'recent_activity': recent_activity,
        'warranty_alert':  warranty_alert,
        'pending_corrections': pending_corrections,
    })

@login_required
def equipment_list(request):
    form = EquipmentSearchForm(request.GET)
    qs = Equipment.objects.select_related('category','location').all()
    if form.is_valid():
        q = form.cleaned_data.get('q')
        if q: qs = qs.filter(Q(inventory_code__icontains=q)|Q(name__icontains=q)|Q(serial_number__icontains=q)|Q(brand__icontains=q)|Q(model__icontains=q))
        if form.cleaned_data.get('status'): qs = qs.filter(status=form.cleaned_data['status'])
    brands = Equipment.objects.values_list('brand', flat=True).distinct().order_by('brand')
    paginator = Paginator(qs, 25)
    page = paginator.get_page(request.GET.get('page'))
    return render(request, 'inventory/equipment_list.html', {'page_obj': page, 'form': form, 'total': paginator.count, 'brands': brands})

@login_required
def equipment_detail(request, pk):
    eq = get_object_or_404(Equipment.objects.select_related('category','location','supplier','created_by'), pk=pk)
    assignments = eq.assignments.select_related('location','assigned_by','new_user','previous_user').all()[:20]
    maintenance = eq.maintenance_records.all()[:20]
    tickets = eq.tickets.all()[:10]
    photos = eq.additional_photos.all()
    return render(request, 'inventory/equipment_detail.html', {
        'equipment': eq, 'assignments': assignments, 'maintenance': maintenance, 'tickets': tickets, 'photos': photos})

@login_required
@captura_required
def equipment_create(request):
    if request.method == 'POST':
        form = EquipmentForm(request.POST, request.FILES)
        if form.is_valid():
            eq = form.save(commit=False)
            eq.created_by = request.user
            if not eq.name: eq.name = f"{eq.brand} {eq.model}"
            eq.save()
            log_activity(request.user, 'bi-plus-circle', 'success',
                f'Registró equipo {eq.inventory_code}', eq.get_absolute_url(),
                activity_type='equipment_created', equipment_id=eq.pk)
            AuditLog.objects.create(user=request.user, action='create', model_name='Equipment',
                object_id=str(eq.pk), object_repr=str(eq), ip_address=get_client_ip(request))
            messages.success(request, f'Equipo {eq.inventory_code} creado.')
            return redirect('inventory:equipment_detail', pk=eq.pk)
    else:
        form = EquipmentForm()
    return render(request, 'inventory/equipment_form.html', {'form': form, 'title': 'Nuevo Equipo'})

@login_required
@captura_required
def equipment_update(request, pk):
    eq = get_object_or_404(Equipment, pk=pk)
    if request.method == 'POST':
        form = EquipmentForm(request.POST, request.FILES, instance=eq)
        if form.is_valid():
            form.save()
            log_activity(request.user, 'bi-pencil', 'warning',
                f'Editó equipo {eq.inventory_code}', eq.get_absolute_url(),
                activity_type='equipment_updated', equipment_id=eq.pk)
            messages.success(request, f'Equipo {eq.inventory_code} actualizado.')
            return redirect('inventory:equipment_detail', pk=eq.pk)
    else:
        form = EquipmentForm(instance=eq)
    return render(request, 'inventory/equipment_form.html', {'form': form, 'title': f'Editar: {eq.inventory_code}', 'equipment': eq})

@login_required
@captura_required
def equipment_assign(request, pk):
    eq = get_object_or_404(Equipment, pk=pk)
    if eq.status == 'assigned':
        messages.warning(request, 'Equipo ya asignado. Devuélvelo primero.')
        return redirect('inventory:equipment_detail', pk=pk)
    if request.method == 'POST':
        form = AssignmentForm(request.POST)
        if form.is_valid():
            a = form.save(commit=False)
            a.equipment = eq
            a.assigned_by = request.user
            a.previous_user = eq.assigned_to
            a.client_info = {'user_agent': request.META.get('HTTP_USER_AGENT',''), 'ip': get_client_ip(request)}
            a.save()
            eq.status = 'assigned'
            eq.assigned_to = a.new_user
            eq.assigned_department = a.department
            if a.location: eq.location = a.location
            eq.save()
            name = a.assigned_to_name or str(a.new_user or 'N/A')
            log_activity(request.user, 'bi-person-check', 'primary',
                f'Asignó {eq.inventory_code} a {name}', eq.get_absolute_url(),
                activity_type='equipment_assigned', equipment_id=eq.pk)
            messages.success(request, f'Equipo asignado a {name}.')
            return redirect('inventory:equipment_detail', pk=pk)
    else:
        form = AssignmentForm()
    return render(request, 'inventory/assignment_form.html', {'form': form, 'equipment': eq})

@login_required
@captura_required
def equipment_return(request, pk):
    eq = get_object_or_404(Equipment, pk=pk)
    active = eq.assignments.filter(returned_date__isnull=True).first()
    if not active:
        messages.warning(request, 'No hay asignación activa.')
        return redirect('inventory:equipment_detail', pk=pk)
    if request.method == 'POST':
        active.returned_date = timezone.now()
        active.notes += f"\nDevolución: {request.POST.get('notes','')}"
        active.save()
        eq.status = 'available'
        eq.assigned_to = None
        eq.assigned_department = ''
        eq.save()
        log_activity(request.user, 'bi-box-arrow-in-left', 'info',
            f'Devolvió {eq.inventory_code}', eq.get_absolute_url(),
            activity_type='equipment_unassigned', equipment_id=eq.pk)
        messages.success(request, 'Devolución registrada.')
        return redirect('inventory:equipment_detail', pk=pk)
    return render(request, 'inventory/return_form.html', {'equipment': eq, 'assignment': active})

@login_required
@admin_required
def category_list(request):
    items = Category.objects.annotate(count=Count('equipments'))
    return render(request, 'inventory/catalog_list.html', {'items': items, 'title': 'Categorías', 'type': 'category'})

@login_required
@admin_required
def category_form_view(request, pk=None):
    instance = get_object_or_404(Category, pk=pk) if pk else None
    if request.method == 'POST':
        form = CategoryForm(request.POST, instance=instance)
        if form.is_valid(): form.save(); messages.success(request, 'Guardado.'); return redirect('inventory:category_list')
    else:
        form = CategoryForm(instance=instance)
    return render(request, 'inventory/catalog_form.html', {'form': form, 'title': 'Categoría'})

@login_required
@admin_required
def location_list(request):
    items = Location.objects.annotate(count=Count('equipments'))
    return render(request, 'inventory/catalog_list.html', {'items': items, 'title': 'Ubicaciones', 'type': 'location'})

@login_required
@admin_required
def location_form_view(request, pk=None):
    instance = get_object_or_404(Location, pk=pk) if pk else None
    if request.method == 'POST':
        form = LocationForm(request.POST, instance=instance)
        if form.is_valid(): form.save(); messages.success(request, 'Guardado.'); return redirect('inventory:location_list')
    else:
        form = LocationForm(instance=instance)
    return render(request, 'inventory/catalog_form.html', {'form': form, 'title': 'Ubicación'})

@login_required
@admin_required
def supplier_list(request):
    items = Supplier.objects.annotate(count=Count('equipments'))
    return render(request, 'inventory/catalog_list.html', {'items': items, 'title': 'Proveedores', 'type': 'supplier'})

@login_required
@admin_required
def supplier_form_view(request, pk=None):
    instance = get_object_or_404(Supplier, pk=pk) if pk else None
    if request.method == 'POST':
        form = SupplierForm(request.POST, instance=instance)
        if form.is_valid(): form.save(); messages.success(request, 'Guardado.'); return redirect('inventory:supplier_list')
    else:
        form = SupplierForm(instance=instance)
    return render(request, 'inventory/catalog_form.html', {'form': form, 'title': 'Proveedor'})

@login_required
def qr_scanner(request):
    return render(request, 'inventory/qr_scanner.html')

@login_required
def api_search(request):
    q = request.GET.get('q', '')
    if len(q) < 2: return JsonResponse({'results': []})
    eqs = Equipment.objects.filter(Q(inventory_code__icontains=q)|Q(name__icontains=q)|Q(serial_number__icontains=q))[:10]
    return JsonResponse({'results': [{'id':e.pk,'code':e.inventory_code,'name':e.display_name,'status':e.get_status_display(),'url':e.get_absolute_url()} for e in eqs]})

@login_required
def hardware_detect(request):
    """API para detección de hardware del cliente."""
    if request.method == 'POST':
        import json
        try:
            data = json.loads(request.body)
        except:
            data = request.POST.dict()
        serial = data.get('serial', '')
        platform = data.get('platform', '')
        user_agent = request.META.get('HTTP_USER_AGENT', '')
        ip = get_client_ip(request)

        matched = Equipment.objects.filter(serial_number__iexact=serial).first() if serial else None
        HardwareDetectionLog.objects.create(
            detected_serial=serial, user_agent=user_agent, ip_address=ip,
            platform=platform, was_registered=bool(matched),
            matched_equipment_id=matched.pk if matched else None,
            user=request.user if request.user.is_authenticated else None
        )
        if matched:
            matched.detected_hardware_info = json.dumps(data)
            matched.last_verified_at = timezone.now()
            matched.save(update_fields=['detected_hardware_info','last_verified_at'])
            log_activity(request.user, 'bi-cpu', 'success',
                f'Hardware detectado: {matched.inventory_code}',
                activity_type='hardware_detected', equipment_id=matched.pk)
            return JsonResponse({'found': True, 'equipment': {'id': matched.pk, 'code': matched.inventory_code, 'url': matched.get_absolute_url()}})
        else:
            log_activity(request.user, 'bi-exclamation-triangle', 'warning',
                f'Hardware no registrado: {serial}', activity_type='hardware_unregistered')
            return JsonResponse({'found': False, 'serial': serial})
    return JsonResponse({'error': 'POST required'}, status=400)

@login_required
@captura_required
def equipment_add_photo(request, pk):
    eq = get_object_or_404(Equipment, pk=pk)
    if request.method == 'POST' and request.FILES.get('photo'):
        EquipmentPhoto.objects.create(equipment=eq, photo=request.FILES['photo'], uploaded_by=request.user)
        messages.success(request, 'Foto agregada.')
    return redirect('inventory:equipment_detail', pk=pk)


# ─────────────────────────────────────────────────────────────────────────────
# Vistas de Correcciones — agregadas por update_v31.py
# ─────────────────────────────────────────────────────────────────────────────

@login_required
def correction_list(request):
    from .models import EquipmentCorrection
    if getattr(request.user, 'is_admin_role', False):
        corrections = EquipmentCorrection.objects.select_related(
            'equipment', 'requested_by', 'reviewed_by').all()
    else:
        corrections = EquipmentCorrection.objects.select_related(
            'equipment', 'requested_by').filter(requested_by=request.user)

    status_filter = request.GET.get('status', '')
    if status_filter:
        corrections = corrections.filter(status=status_filter)

    from .models import EquipmentCorrection as EC
    stats_corr = {
        'pending':   EC.objects.filter(status='pending').count(),
        'in_review': EC.objects.filter(status='in_review').count(),
        'approved':  EC.objects.filter(status='approved').count(),
        'rejected':  EC.objects.filter(status='rejected').count(),
    }
    paginator = Paginator(corrections, 25)
    page = paginator.get_page(request.GET.get('page'))
    return render(request, 'inventory/correction_list.html', {
        'page_obj': page,
        'status_filter': status_filter,
        'stats_corr': stats_corr,
    })


@login_required
def correction_create(request, equipment_pk):
    from .models import EquipmentCorrection, CORRECTABLE_FIELDS
    eq = get_object_or_404(Equipment, pk=equipment_pk)
    if request.method == 'POST':
        field_name      = request.POST.get('field_name', '')
        corrected_value = request.POST.get('corrected_value', '').strip()
        reason          = request.POST.get('reason', '').strip()
        if not field_name or not corrected_value or not reason:
            messages.error(request, 'Todos los campos son requeridos.')
        else:
            original_value = str(getattr(eq, field_name, '') or '')
            EquipmentCorrection.objects.create(
                equipment=eq, requested_by=request.user,
                field_name=field_name, original_value=original_value,
                corrected_value=corrected_value, reason=reason,
            )
            log_activity(request.user, 'bi-pencil-square', 'warning',
                f'Solicitó corrección en {eq.inventory_code}: {field_name}',
                eq.get_absolute_url(), equipment_id=eq.pk)
            messages.success(request, 'Solicitud enviada para revisión.')
            return redirect('inventory:equipment_detail', pk=eq.pk)
    from .models import CORRECTABLE_FIELDS as CF
    return render(request, 'inventory/correction_form.html', {
        'equipment': eq, 'correctable_fields': CF,
    })


@login_required
@admin_required
def correction_review(request, pk):
    from .models import EquipmentCorrection
    correction = get_object_or_404(EquipmentCorrection, pk=pk)
    if request.method == 'POST':
        action       = request.POST.get('action')
        review_notes = request.POST.get('review_notes', '').strip()
        if action == 'approve':
            eq    = correction.equipment
            field = correction.field_name
            text_fields = [
                'name','brand','model','serial_number','location_text',
                'assigned_department','invoice_number','notes',
                'purchase_date','warranty_expiry','status','condition',
                'purchase_price','inventory_code',
            ]
            if field in text_fields:
                setattr(eq, field, correction.corrected_value)
                eq.save(update_fields=[field])
            correction.status = 'approved'
            correction.reviewed_by = request.user
            correction.reviewed_at = timezone.now()
            correction.review_notes = review_notes
            correction.save()
            AuditLog.objects.create(
                user=request.user, action='update', model_name='Equipment',
                object_id=str(eq.pk), object_repr=str(eq),
                changes={field: {'old': correction.original_value, 'new': correction.corrected_value}},
                ip_address=get_client_ip(request),
            )
            log_activity(request.user, 'bi-check-circle', 'success',
                f'Aprobó corrección de {eq.inventory_code}: {field}',
                eq.get_absolute_url(), equipment_id=eq.pk)
            messages.success(request, 'Corrección aprobada y aplicada.')
        elif action == 'reject':
            correction.status = 'rejected'
            correction.reviewed_by = request.user
            correction.reviewed_at = timezone.now()
            correction.review_notes = review_notes
            correction.save()
            messages.warning(request, 'Corrección rechazada.')
        return redirect('inventory:correction_list')
    return render(request, 'inventory/correction_review.html', {'correction': correction})


# ─────────────────────────────────────────────────────────────────────────────
# Vistas QR de Equipos
# ─────────────────────────────────────────────────────────────────────────────

def equipment_qr_public(request, pk):
    """Vista pública del QR — no requiere login. Se muestra al escanear."""
    equipment = get_object_or_404(
        Equipment.objects.select_related('category', 'location', 'assigned_to'),
        pk=pk
    )
    return render(request, 'inventory/equipment_qr_public.html', {'equipment': equipment})


@login_required
def equipment_generate_qr(request, pk):
    """Genera o regenera el QR de un equipo."""
    from .models import generate_equipment_qr
    equipment = get_object_or_404(Equipment, pk=pk)
    success   = generate_equipment_qr(equipment, request)
    if success:
        messages.success(request, f'QR generado para {equipment.inventory_code}.')
    else:
        messages.error(request, 'Error al generar el QR. Verifica que qrcode esté instalado.')
    return redirect('inventory:equipment_detail', pk=pk)


@login_required
def equipment_print_qr(request, pk):
    """Página de impresión del QR de un equipo."""
    equipment = get_object_or_404(Equipment, pk=pk)
    # Asegurar que tiene QR
    if not equipment.qr_code:
        from .models import generate_equipment_qr
        generate_equipment_qr(equipment, request)
        equipment.refresh_from_db()
    return render(request, 'inventory/equipment_print_qr.html', {'equipment': equipment})


@login_required
def equipment_print_qr_bulk(request):
    """Página de impresión masiva de QRs — todos los equipos seleccionados."""
    pks = request.GET.get('pks', '')
    if pks:
        pk_list   = [int(p) for p in pks.split(',') if p.strip().isdigit()]
        equipments = Equipment.objects.filter(pk__in=pk_list).order_by('inventory_code')
    else:
        # Si no se especifican, usar los últimos 20
        equipments = Equipment.objects.filter(qr_code__isnull=False).exclude(
            qr_code=''
        ).order_by('inventory_code')[:20]

    # Generar QR para los que no lo tienen
    from .models import generate_equipment_qr
    for eq in equipments:
        if not eq.qr_code:
            generate_equipment_qr(eq, request)
            eq.refresh_from_db()

    return render(request, 'inventory/equipment_print_qr_bulk.html', {
        'equipments': equipments,
    })
