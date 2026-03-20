import csv, io
from datetime import timedelta
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.db.models import Count, Sum, Avg, Q
from django.utils import timezone
from accounts.models import AuditLog, User
from inventory.models import Equipment, Category, Location, Assignment
from maintenance.models import MaintenanceRecord
from tickets.models import Ticket

@login_required
def report_dashboard(request):
    return render(request, 'reports/dashboard.html', {
        'equipment_count': Equipment.objects.count(),
        'user_count': User.objects.filter(is_active=True).count(),
    })

@login_required
def export_inventory_csv(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="inventario.csv"'
    response.write('\ufeff')
    w = csv.writer(response)
    w.writerow(['Código','Nombre','Categoría','Marca','Modelo','No. Serie','Estado','Condición',
                'Ubicación','Asignado a','Departamento','Precio','Fecha compra','Garantía','Notas'])
    for e in Equipment.objects.select_related('category','location').all():
        w.writerow([e.inventory_code, e.name, e.category.name if e.category else '',
            e.brand, e.model, e.serial_number, e.get_status_display(), e.get_condition_display(),
            str(e.location) if e.location else '', e.assigned_to, e.assigned_department,
            e.purchase_price or '', e.purchase_date or '', e.warranty_expiry or '', e.notes])
    return response

@login_required
def export_assignments_csv(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="asignaciones.csv"'
    response.write('\ufeff')
    w = csv.writer(response)
    w.writerow(['Código Equipo','Equipo','Asignado a','Departamento','Ubicación','Fecha asignación','Fecha devolución','Estado'])
    for a in Assignment.objects.select_related('equipment','location').all():
        w.writerow([a.equipment.inventory_code, a.equipment.name, a.assigned_to, a.department,
            str(a.location) if a.location else '', a.assigned_date, a.returned_date or '',
            'Activa' if a.is_active else 'Finalizada'])
    return response

@login_required
def export_maintenance_csv(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="mantenimientos.csv"'
    response.write('\ufeff')
    w = csv.writer(response)
    w.writerow(['Equipo','Tipo','Título','Estado','Fecha programada','Fecha completado','Costo','Realizado por'])
    for m in MaintenanceRecord.objects.select_related('equipment').all():
        w.writerow([m.equipment.inventory_code, m.get_maintenance_type_display(), m.title,
            m.get_status_display(), m.scheduled_date, m.completed_date or '', m.cost or '', m.performed_by])
    return response

@login_required
def export_inventory_pdf(request):
    # Simple PDF export using reportlab if available, otherwise CSV fallback
    try:
        from reportlab.lib.pagesizes import letter, landscape
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib import colors

        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = 'attachment; filename="inventario.pdf"'
        doc = SimpleDocTemplate(response, pagesize=landscape(letter))
        styles = getSampleStyleSheet()
        data = [['Código','Nombre','Categoría','Estado','Asignado a','Ubicación']]
        for e in Equipment.objects.select_related('category','location').all()[:500]:
            data.append([e.inventory_code, e.name[:30], e.category.name if e.category else '',
                e.get_status_display(), e.assigned_to[:20] or '-', str(e.location)[:20] if e.location else '-'])
        t = Table(data)
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1A1F36')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('FONTSIZE', (0,0), (-1,-1), 8),
            ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#F5F5F5')]),
        ]))
        doc.build([Paragraph('Inventario de Equipos', styles['Title']), t])
        return response
    except ImportError:
        return export_inventory_csv(request)
