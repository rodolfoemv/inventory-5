import csv, io, json
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse
from accounts.decorators import captura_required
from accounts.models import log_activity, AuditLog, get_client_ip
from inventory.models import Equipment, Category
from .models import ImportLog

IMPORT_FIELDS = [
    ('inventario',     'inventory_code',      True,  'Codigo unico de inventario',       'INV-001'),
    ('nombre',         'name',                False, 'Nombre del equipo',                'Laptop Dell'),
    ('marca',          'brand',               True,  'Marca del equipo',                 'Dell'),
    ('modelo',         'model',               True,  'Modelo del equipo',                'Latitude 5540'),
    ('serie',          'serial_number',       True,  'Numero de serie unico',            'ABC123'),
    ('categoria',      'category',            False, 'Categoria (se crea si no existe)', 'Laptops'),
    ('estado',         'status',              False, 'available/assigned/maintenance',    'available'),
    ('condicion',      'condition',           False, 'new/good/fair/poor/damaged',        'new'),
    ('ubicacion',      'location_text',       False, 'Ubicacion fisica',                 'Oficina TI'),
    ('departamento',   'assigned_department', False, 'Departamento asignado',            'Sistemas'),
    ('fecha_compra',   'purchase_date',       False, 'Fecha compra YYYY-MM-DD',          '2024-01-15'),
    ('precio_compra',  'purchase_price',      False, 'Precio numero',                    '25000.00'),
    ('garantia_vence', 'warranty_expiry',     False, 'Garantia YYYY-MM-DD',              '2027-01-15'),
    ('numero_factura', 'invoice_number',      False, 'No. factura o pedido',             'FAC-001'),
    ('descripcion',    'description',         False, 'Descripcion detallada',            'Equipo TI'),
    ('notas',          'notes',               False, 'Notas u observaciones',            'Con cargador'),
]

VALID_STATUSES   = {'available', 'assigned', 'maintenance', 'retired', 'disposed'}
VALID_CONDITIONS = {'new', 'good', 'fair', 'poor', 'damaged'}


def normalize_key(k):
    k = (k or '').strip().lower()
    for a, b in [('\u00e1','a'),('\u00e9','e'),('\u00ed','i'),('\u00f3','o'),('\u00fa','u')]:
        k = k.replace(a, b)
    return k


def parse_row(row, line_num):
    errors = []
    data   = {}
    inv = str(row.get('inventario', '') or '').strip()
    if not inv:
        errors.append('Codigo de inventario vacio')
    else:
        data['inventory_code'] = inv
    data['name'] = str(row.get('nombre', '') or '').strip() or inv
    brand = str(row.get('marca', '') or '').strip()
    if not brand:
        errors.append('Marca vacia')
    else:
        data['brand'] = brand
    model = str(row.get('modelo', '') or '').strip()
    if not model:
        errors.append('Modelo vacio')
    else:
        data['model'] = model
    serial = str(row.get('serie', '') or '').strip()
    if not serial:
        errors.append('Numero de serie vacio')
    else:
        data['serial_number'] = serial
    data['category_name']       = str(row.get('categoria', '')      or '').strip() or 'Sin categoria'
    status = str(row.get('estado', '') or '').strip().lower() or 'available'
    if status not in VALID_STATUSES:
        errors.append(f'Estado invalido: "{status}". Validos: {", ".join(VALID_STATUSES)}')
    else:
        data['status'] = status
    condition = str(row.get('condicion', '') or '').strip().lower() or 'new'
    if condition not in VALID_CONDITIONS:
        errors.append(f'Condicion invalida: "{condition}". Validas: {", ".join(VALID_CONDITIONS)}')
    else:
        data['condition'] = condition
    data['location_text']       = str(row.get('ubicacion', '')       or '').strip()
    data['assigned_department'] = str(row.get('departamento', '')    or '').strip()
    data['invoice_number']      = str(row.get('numero_factura', '')  or '').strip()
    data['description']         = str(row.get('descripcion', '')     or '').strip()
    data['notes']               = str(row.get('notas', '')           or '').strip()
    for fld, key in [('fecha_compra', 'purchase_date'), ('garantia_vence', 'warranty_expiry')]:
        val = str(row.get(fld, '') or '').strip()
        if val:
            try:
                from datetime import date
                p = val.replace('/', '-').split('-')
                data[key] = date(int(p[0]), int(p[1]), int(p[2]))
            except Exception:
                errors.append(f'{fld} invalida: "{val}" (usa YYYY-MM-DD)')
    precio = str(row.get('precio_compra', '') or '').strip()
    if precio:
        try:
            data['purchase_price'] = float(precio.replace(',', ''))
        except Exception:
            errors.append(f'Precio invalido: "{precio}"')
    return data, errors


def read_file(f):
    filename = f.name.lower()
    rows = []
    if filename.endswith('.csv'):
        decoded = f.read().decode('utf-8-sig')
        reader  = csv.DictReader(io.StringIO(decoded))
        for row in reader:
            rows.append({normalize_key(k): v for k, v in row.items()})
    else:
        import openpyxl
        wb = openpyxl.load_workbook(f)
        ws = wb.active
        headers = [normalize_key(str(c.value or '')) for c in ws[1]]
        for row in ws.iter_rows(min_row=2, values_only=True):
            if not any(row):
                continue
            rows.append(dict(zip(headers, [str(v or '') for v in row])))
    return rows


@login_required
@captura_required
def import_view(request):
    logs = ImportLog.objects.filter(user=request.user)[:10]

    if request.method == 'POST' and request.POST.get('action') == 'validate':
        f = request.FILES.get('file')
        if not f:
            messages.error(request, 'Selecciona un archivo.')
            return render(request, 'imports/import.html', {'logs': logs})
        fname = f.name.lower()
        if not (fname.endswith('.csv') or fname.endswith('.xlsx') or fname.endswith('.xls')):
            messages.error(request, 'Formato no soportado. Usa CSV, XLS o XLSX.')
            return render(request, 'imports/import.html', {'logs': logs})
        try:
            rows = read_file(f)
        except Exception as e:
            messages.error(request, f'Error al leer el archivo: {e}')
            return render(request, 'imports/import.html', {'logs': logs})
        if not rows:
            messages.error(request, 'El archivo esta vacio.')
            return render(request, 'imports/import.html', {'logs': logs})
        valid_rows   = []
        invalid_rows = []
        for i, row in enumerate(rows, 1):
            data, errors = parse_row(row, i)
            if errors:
                invalid_rows.append({'line': i, 'errors': errors, 'data': row})
            else:
                exists = Equipment.objects.filter(inventory_code=data.get('inventory_code', '')).exists()
                serial_exists = bool(data.get('serial_number')) and Equipment.objects.filter(serial_number=data['serial_number']).exists()
                warnings = []
                if exists:
                    warnings.append(f'Codigo {data["inventory_code"]} ya existe, se actualizara')
                if serial_exists:
                    warnings.append(f'Serie {data["serial_number"]} ya existe en otro equipo')
                valid_rows.append({'line': i, 'data': data, 'warnings': warnings, 'is_update': exists})
        request.session['import_valid_rows'] = json.dumps([r['data'] for r in valid_rows], default=str)
        request.session['import_filename']   = f.name
        request.session['import_total']      = len(rows)
        return render(request, 'imports/import_preview.html', {
            'valid_rows':    valid_rows,
            'invalid_rows':  invalid_rows,
            'filename':      f.name,
            'total':         len(rows),
            'total_valid':   len(valid_rows),
            'total_invalid': len(invalid_rows),
        })

    if request.method == 'POST' and request.POST.get('action') == 'confirm':
        raw      = request.session.get('import_valid_rows', '[]')
        filename = request.session.get('import_filename', 'archivo')
        rows_data = json.loads(raw)
        rows_ok = rows_err = 0
        errors  = []
        for data in rows_data:
            try:
                cat_name = data.pop('category_name', 'Sin categoria')
                cat, _   = Category.objects.get_or_create(name=cat_name)
                data['category']   = cat
                data['created_by'] = request.user
                inv_code = data.pop('inventory_code')
                Equipment.objects.update_or_create(inventory_code=inv_code, defaults=data)
                rows_ok += 1
            except Exception as e:
                errors.append(f'{data.get("inventory_code", "?")}: {str(e)[:80]}')
                rows_err += 1
        request.session.pop('import_valid_rows', None)
        request.session.pop('import_filename', None)
        ImportLog.objects.create(filename=filename, rows_total=rows_ok + rows_err,
            rows_success=rows_ok, rows_error=rows_err, errors=errors, user=request.user)
        log_activity(request.user, 'bi-upload', 'info', f'Importo {rows_ok} equipos desde {filename}')
        AuditLog.objects.create(user=request.user, action='import', model_name='Equipment',
            object_repr=f'{filename}: {rows_ok} OK, {rows_err} errores', ip_address=get_client_ip(request))
        if rows_err:
            messages.warning(request, f'Importacion completada: {rows_ok} exitosos, {rows_err} con error.')
        else:
            messages.success(request, f'{rows_ok} equipos importados correctamente.')
        return redirect('imports:import_view')

    return render(request, 'imports/import.html', {'logs': logs})


@login_required
def download_template(request):
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter
        wb  = openpyxl.Workbook()
        ws  = wb.active
        ws.title = 'Equipos'
        TEAL  = PatternFill('solid', fgColor='0D9488')
        RED   = PatternFill('solid', fgColor='FEE2E2')
        GRAY  = PatternFill('solid', fgColor='F1F5F9')
        GREEN = PatternFill('solid', fgColor='F0FDF4')
        for col, f in enumerate(IMPORT_FIELDS, 1):
            c = ws.cell(row=1, column=col, value=f[0].upper())
            c.font      = Font(bold=True, color='FFFFFF', size=10)
            c.fill      = TEAL
            c.alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 28
        for col, f in enumerate(IMPORT_FIELDS, 1):
            c = ws.cell(row=2, column=col, value=('*REQUERIDO: ' if f[2] else 'Opcional: ') + f[3])
            c.font      = Font(italic=True, size=8, color='DC2626' if f[2] else '6B7280')
            c.fill      = RED if f[2] else GRAY
            c.alignment = Alignment(wrap_text=True, vertical='top')
        ws.row_dimensions[2].height = 36
        for col, f in enumerate(IMPORT_FIELDS, 1):
            c = ws.cell(row=3, column=col, value=f[4])
            c.fill = GREEN
            c.font = Font(size=9)
        widths = [14,22,14,18,18,16,14,12,22,18,14,14,16,16,26,22]
        for i, w in enumerate(widths[:len(IMPORT_FIELDS)], 1):
            ws.column_dimensions[get_column_letter(i)].width = w
        ws.freeze_panes = 'A3'
        ws2 = wb.create_sheet('Valores Validos')
        ws2.column_dimensions['A'].width = 20
        ws2.column_dimensions['B'].width = 22
        ws2.column_dimensions['C'].width = 38
        catalog = [
            ('ESTADO', '', ''),
            ('available',   'Disponible',         'Sin asignar, listo para uso'),
            ('assigned',    'Asignado',            'Asignado a usuario o departamento'),
            ('maintenance', 'En mantenimiento',    'En servicio tecnico'),
            ('retired',     'Retirado',            'Fuera de operacion'),
            ('disposed',    'Dado de baja',        'Desechado o vendido'),
            ('', '', ''),
            ('CONDICION', '', ''),
            ('new',     'Nuevo',      'Recien adquirido, sin uso'),
            ('good',    'Bueno',      'Buen estado, funcionando correctamente'),
            ('fair',    'Regular',    'Funciona con desgaste visible'),
            ('poor',    'Deficiente', 'Problemas menores, requiere atencion'),
            ('damaged', 'Danado',     'Dano fisico o falla funcional'),
            ('', '', ''),
            ('FECHAS',  'Formato: YYYY-MM-DD', 'Ejemplo: 2024-01-15'),
            ('PRECIO',  'Numero decimal',       'Ejemplo: 25000.00 sin comas ni $'),
        ]
        for r, (a, b, c) in enumerate(catalog, 1):
            ws2.cell(row=r, column=1, value=a)
            ws2.cell(row=r, column=2, value=b)
            ws2.cell(row=r, column=3, value=c)
            if not b and a:
                for col in range(1, 4):
                    cell = ws2.cell(row=r, column=col)
                    cell.font = Font(bold=True, color='FFFFFF')
                    cell.fill = TEAL
        output = io.BytesIO()
        wb.save(output)
        output.seek(0)
        response = HttpResponse(output.read(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = 'attachment; filename="plantilla_equipos.xlsx"'
        return response
    except ImportError:
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="plantilla_equipos.csv"'
        response.write('\ufeff')
        w = csv.writer(response)
        w.writerow([f[0] for f in IMPORT_FIELDS])
        w.writerow([f[4] for f in IMPORT_FIELDS])
        return response
