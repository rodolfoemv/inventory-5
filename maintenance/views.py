import json, calendar
from datetime import date, timedelta
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count, Q
from accounts.decorators import captura_required
from accounts.models import log_activity
from .models import MaintenanceRecord
from .forms import MaintenanceForm

@login_required
def maintenance_list(request):
    records = MaintenanceRecord.objects.select_related('equipment').all()
    tab = request.GET.get('tab', 'all')
    if tab == 'pending': records = records.filter(status='pending')
    elif tab == 'completed': records = records.filter(status='completed')

    stats = {
        'total': MaintenanceRecord.objects.count(),
        'pending': MaintenanceRecord.objects.filter(status='pending').count(),
        'in_progress': MaintenanceRecord.objects.filter(status='in_progress').count(),
        'completed': MaintenanceRecord.objects.filter(status='completed').count(),
        'overdue': MaintenanceRecord.objects.filter(status='overdue').count(),
    }

    # Calendar data
    today = date.today()
    year = int(request.GET.get('year', today.year))
    month = int(request.GET.get('month', today.month))
    cal = calendar.Calendar(firstweekday=0)
    month_days = cal.monthdayscalendar(year, month)

    events = MaintenanceRecord.objects.filter(
        scheduled_date__year=year, scheduled_date__month=month
    ).values('scheduled_date','maintenance_type','title')
    events_by_day = {}
    for e in events:
        d = e['scheduled_date'].day
        events_by_day.setdefault(d, []).append(e)

    month_name = calendar.month_name[month] if hasattr(calendar, 'month_name') else str(month)
    months_es = {1:'Enero',2:'Febrero',3:'Marzo',4:'Abril',5:'Mayo',6:'Junio',
                 7:'Julio',8:'Agosto',9:'Septiembre',10:'Octubre',11:'Noviembre',12:'Diciembre'}

    prev_month = month - 1 if month > 1 else 12
    prev_year = year if month > 1 else year - 1
    next_month = month + 1 if month < 12 else 1
    next_year = year if month < 12 else year + 1

    return render(request, 'maintenance/list.html', {
        'records': records, 'stats': stats, 'tab': tab,
        'month_days': month_days, 'events_by_day': events_by_day,
        'year': year, 'month': month, 'month_name': months_es.get(month, ''),
        'today': today,
        'prev_month': prev_month, 'prev_year': prev_year,
        'next_month': next_month, 'next_year': next_year,
        'type_choices': MaintenanceRecord.Type.choices,
    })

@login_required
@captura_required
def maintenance_create(request):
    if request.method == 'POST':
        form = MaintenanceForm(request.POST)
        if form.is_valid():
            m = form.save(commit=False)
            m.created_by = request.user
            m.save()
            log_activity(request.user, 'bi-tools', 'warning', f'Programó mantenimiento: {m.title}')
            messages.success(request, 'Mantenimiento programado.')
            return redirect('maintenance:list')
    else:
        form = MaintenanceForm()
    return render(request, 'maintenance/form.html', {'form': form, 'title': 'Programar Mantenimiento'})

@login_required
@captura_required
def maintenance_complete(request, pk):
    record = get_object_or_404(MaintenanceRecord, pk=pk)
    record.status = 'completed'
    record.completed_date = date.today()
    record.save()
    messages.success(request, 'Mantenimiento completado.')
    return redirect('maintenance:list')
