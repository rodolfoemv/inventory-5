from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count, Avg, Q, F
from django.utils import timezone
from django.http import JsonResponse
from accounts.decorators import captura_required, admin_required
from accounts.models import log_activity, User
from .models import Ticket, TicketComment, TicketStatusHistory, ServiceCatalog, TechnicianSpecialty
from .forms import TicketForm, CommentForm, ServiceCatalogForm, TechnicianSpecialtyForm

@login_required
def ticket_list(request):
    tickets = Ticket.objects.select_related('requester','assigned_to','equipment').all()
    status = request.GET.get('status', '')
    priority = request.GET.get('priority', '')
    q = request.GET.get('q', '')
    if status: tickets = tickets.filter(status=status)
    if priority: tickets = tickets.filter(priority=priority)
    if q: tickets = tickets.filter(Q(number__icontains=q)|Q(title__icontains=q)|Q(description__icontains=q))

    now = timezone.now()
    stats = {
        'total': Ticket.objects.count(),
        'open': Ticket.objects.filter(status='open').count(),
        'assigned': Ticket.objects.filter(status='assigned').count(),
        'in_progress': Ticket.objects.filter(status='in_progress').count(),
        'resolved': Ticket.objects.filter(status='resolved').count(),
        'sla_breached': Ticket.objects.filter(sla_deadline__lt=now).exclude(status__in=['resolved','closed','cancelled']).count(),
    }
    return render(request, 'tickets/list.html', {'tickets': tickets, 'stats': stats, 'q': q,
        'status_filter': status, 'priority_filter': priority})

@login_required
@captura_required
def ticket_create(request):
    if request.method == 'POST':
        form = TicketForm(request.POST)
        if form.is_valid():
            t = form.save(commit=False)
            t.requester = request.user
            if t.service_catalog:
                t.sla_hours = t.service_catalog.sla_hours
                if not t.priority or t.priority == 'medium':
                    t.priority = t.service_catalog.default_priority
            t.save()
            log_activity(request.user, 'bi-ticket-perforated', 'primary',
                f'Creó ticket #{t.number}: {t.title}', activity_type='ticket_created')
            messages.success(request, f'Ticket #{t.number} creado.')
            return redirect('tickets:list')
    else:
        form = TicketForm()
    return render(request, 'tickets/form.html', {'form': form, 'title': 'Nuevo Ticket'})

@login_required
def ticket_detail(request, pk):
    ticket = get_object_or_404(Ticket.objects.select_related('requester','assigned_to','equipment','service_catalog'), pk=pk)
    comments = ticket.comments.select_related('author').all()
    status_history = ticket.status_history.select_related('changed_by').all()[:20]
    if request.method == 'POST':
        cform = CommentForm(request.POST)
        if cform.is_valid():
            c = cform.save(commit=False)
            c.ticket = ticket
            c.author = request.user
            c.save()
            messages.success(request, 'Comentario agregado.')
            return redirect('tickets:detail', pk=pk)
    else:
        cform = CommentForm()
    return render(request, 'tickets/detail.html', {
        'ticket': ticket, 'comments': comments, 'comment_form': cform,
        'status_history': status_history,
        'status_choices': Ticket.Status.choices,
    })

def _change_ticket_status(ticket, new_status, user, notes=''):
    old_status = ticket.status
    ticket.status = new_status
    now = timezone.now()
    if new_status == 'assigned' and not ticket.assigned_at: ticket.assigned_at = now
    elif new_status == 'in_progress' and not ticket.started_at: ticket.started_at = now
    elif new_status == 'resolved': ticket.resolved_at = now
    elif new_status == 'closed': ticket.closed_at = now
    if ticket.sla_deadline and now > ticket.sla_deadline and new_status not in ('resolved','closed','cancelled'):
        ticket.sla_breached = True
    ticket.save()
    TicketStatusHistory.objects.create(ticket=ticket, previous_status=old_status, new_status=new_status, changed_by=user, notes=notes)
    TicketComment.objects.create(ticket=ticket, author=user, content=notes or f'Estado cambiado a {new_status}',
        is_status_change=True, previous_status=old_status, new_status=new_status)

@login_required
@captura_required
def ticket_change_status(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    if request.method == 'POST':
        new_status = request.POST.get('status')
        notes = request.POST.get('notes', '')
        if new_status in dict(Ticket.Status.choices):
            _change_ticket_status(ticket, new_status, request.user, notes)
            if new_status == 'resolved':
                ticket.resolution = notes
                ticket.save(update_fields=['resolution'])
            messages.success(request, f'Ticket #{ticket.number} actualizado a {ticket.get_status_display()}.')
    return redirect('tickets:detail', pk=pk)

@login_required
def ticket_pool(request):
    """Pool de trabajo - tickets sin asignar para ingenieros."""
    unassigned = Ticket.objects.filter(status='open', assigned_to__isnull=True).select_related('requester','equipment')
    my_tickets = Ticket.objects.filter(assigned_to=request.user).exclude(status__in=['closed','cancelled']).select_related('requester','equipment')
    return render(request, 'tickets/pool.html', {'unassigned': unassigned, 'my_tickets': my_tickets})

@login_required
def ticket_take(request, pk):
    """Tomar un ticket del pool."""
    ticket = get_object_or_404(Ticket, pk=pk)
    if ticket.status == 'open' and ticket.assigned_to is None:
        ticket.assigned_to = request.user
        _change_ticket_status(ticket, 'assigned', request.user, f'Tomado por {request.user}')
        log_activity(request.user, 'bi-person-check', 'info',
            f'Tomó ticket #{ticket.number}', activity_type='ticket_assigned')
        messages.success(request, f'Ticket #{ticket.number} asignado a ti.')
    return redirect('tickets:detail', pk=pk)

@login_required
def ticket_metrics(request):
    total = Ticket.objects.count()
    open_tickets = Ticket.objects.filter(status='open').count()

    resolved = Ticket.objects.filter(status__in=['resolved','closed']).exclude(resolved_at=None)
    resolution_times = []
    for t in resolved[:200]:
        if t.resolved_at and t.created_at:
            delta = (t.resolved_at - t.created_at).total_seconds() / 3600
            resolution_times.append(delta)
    avg_resolution = round(sum(resolution_times) / len(resolution_times), 1) if resolution_times else 0

    sla_met = resolved.filter(sla_breached=False).count()
    sla_total = resolved.count() or 1
    sla_pct = round(sla_met / sla_total * 100)

    avg_sat = Ticket.objects.filter(satisfaction_rating__isnull=False).aggregate(avg=Avg('satisfaction_rating'))['avg'] or 0
    sat_count = Ticket.objects.filter(satisfaction_rating__isnull=False).count()

    by_category = list(Ticket.objects.values('category').annotate(count=Count('id')).order_by('-count'))
    by_status = list(Ticket.objects.values('status').annotate(count=Count('id')).order_by('status'))
    by_priority = list(Ticket.objects.values('priority').annotate(count=Count('id')).order_by('priority'))

    from django.db.models.functions import TruncMonth
    monthly = list(Ticket.objects.annotate(month=TruncMonth('created_at')).values('month').annotate(count=Count('id')).order_by('month')[:12])

    engineers = User.objects.filter(tickets_assigned__isnull=False).annotate(
        total_tickets=Count('tickets_assigned'),
        resolved_tickets=Count('tickets_assigned', filter=Q(tickets_assigned__status__in=['resolved','closed']))
    ).order_by('-total_tickets')[:10]

    return render(request, 'tickets/metrics.html', {
        'total': total, 'open_tickets': open_tickets, 'avg_resolution': avg_resolution,
        'sla_pct': sla_pct, 'avg_sat': round(avg_sat, 1), 'sat_count': sat_count,
        'by_category': by_category, 'by_status': by_status, 'by_priority': by_priority,
        'monthly': monthly, 'engineers': engineers,
    })

@login_required
@admin_required
def service_catalog_list(request):
    services = ServiceCatalog.objects.all()
    return render(request, 'tickets/service_catalog.html', {'services': services})

@login_required
@admin_required
def service_catalog_form(request, pk=None):
    instance = get_object_or_404(ServiceCatalog, pk=pk) if pk else None
    if request.method == 'POST':
        form = ServiceCatalogForm(request.POST, instance=instance)
        if form.is_valid():
            form.save()
            messages.success(request, 'Servicio guardado.')
            return redirect('tickets:service_catalog')
    else:
        form = ServiceCatalogForm(instance=instance)
    return render(request, 'tickets/service_form.html', {'form': form, 'title': 'Servicio de Soporte'})

@login_required
@admin_required
def technician_specialties_view(request):
    specialties = TechnicianSpecialty.objects.select_related('technician','service_catalog').all()
    if request.method == 'POST':
        form = TechnicianSpecialtyForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Especialidad asignada.')
            return redirect('tickets:specialties')
    else:
        form = TechnicianSpecialtyForm()
    return render(request, 'tickets/specialties.html', {'specialties': specialties, 'form': form})
