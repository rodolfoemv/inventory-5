from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from accounts.decorators import admin_required
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.core.paginator import Paginator
from django.db.models import Q, Count

from .models import Switch, SwitchPort, VLAN, PortVLANAssignment
from .forms import SwitchForm, VLANForm, SwitchPortForm


# ── SWITCHES ──────────────────────────────────────────────────────────────────
@login_required
def switch_list(request):
    qs = Switch.objects.annotate(
        port_used=Count('ports', filter=Q(ports__is_active=True))
    ).order_by('name')
    q = request.GET.get('q', '')
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(ip_address__icontains=q) |
                       Q(location__icontains=q) | Q(serial_number__icontains=q))
    status = request.GET.get('status', '')
    if status:
        qs = qs.filter(status=status)

    stats = {
        'total':    Switch.objects.count(),
        'activos':  Switch.objects.filter(status='active').count(),
        'falla':    Switch.objects.filter(status='fault').count(),
        'vlans':    VLAN.objects.filter(is_active=True).count(),
    }
    paginator = Paginator(qs, 20)
    page = paginator.get_page(request.GET.get('page'))
    return render(request, 'network/switch_list.html', {
        'page_obj': page, 'q': q, 'status': status, 'stats': stats,
        'status_choices': Switch.Status.choices,
    })


@login_required
def switch_detail(request, pk):
    switch = get_object_or_404(
        Switch.objects.prefetch_related('ports__vlan_assignments__vlan'), pk=pk
    )
    copper_ports = switch.ports.filter(port_type='copper').order_by('port_number')
    sfp_ports    = switch.ports.filter(port_type__in=['sfp','sfp+']).order_by('port_number')
    vlans_usadas = VLAN.objects.filter(
        port_assignments__port__switch=switch
    ).distinct().order_by('vlan_id')

    qr_b64 = switch.generate_qr_base64(request)
    return render(request, 'network/switch_detail.html', {
        'switch': switch,
        'copper_ports': copper_ports,
        'sfp_ports': sfp_ports,
        'vlans_usadas': vlans_usadas,
        'qr_b64': qr_b64,
    })


@login_required
def switch_create(request):
    form = SwitchForm(request.POST or None)
    if form.is_valid():
        switch = form.save()
        switch.initialize_ports()
        messages.success(request, f'Switch {switch.name} creado con {switch.total_ports + switch.total_sfp} puertos.')
        return redirect('network:switch_detail', pk=switch.pk)
    return render(request, 'network/switch_form.html', {'form': form, 'title': 'Nuevo Switch'})


@login_required
def switch_update(request, pk):
    switch = get_object_or_404(Switch, pk=pk)
    form = SwitchForm(request.POST or None, instance=switch)
    if form.is_valid():
        form.save()
        messages.success(request, 'Switch actualizado.')
        return redirect('network:switch_detail', pk=switch.pk)
    return render(request, 'network/switch_form.html', {'form': form, 'title': f'Editar — {switch.name}', 'switch': switch})


@login_required
def switch_delete(request, pk):
    switch = get_object_or_404(Switch, pk=pk)
    if request.method == 'POST':
        name = switch.name
        switch.delete()
        messages.success(request, f'Switch {name} eliminado.')
        return redirect('network:switch_list')
    return render(request, 'network/switch_confirm_delete.html', {'switch': switch})


# ── PUERTOS ───────────────────────────────────────────────────────────────────
@login_required
def port_edit(request, switch_pk, port_pk):
    switch = get_object_or_404(Switch, pk=switch_pk)
    port   = get_object_or_404(SwitchPort, pk=port_pk, switch=switch)
    form   = SwitchPortForm(request.POST or None, instance=port)
    if form.is_valid():
        form.save()
        messages.success(request, f'Puerto {port.port_label} actualizado.')
        return redirect('network:switch_detail', pk=switch.pk)
    return render(request, 'network/port_form.html', {'form': form, 'switch': switch, 'port': port})


@login_required
def port_bulk_edit(request, switch_pk):
    """Edición masiva de VLANs en todos los puertos desde el detalle del switch."""
    switch = get_object_or_404(Switch, pk=switch_pk)
    if request.method == 'POST':
        vlans_all = {v.pk: v for v in VLAN.objects.all()}
        updated = 0
        for port in switch.ports.all():
            mode  = request.POST.get(f'mode_{port.pk}', port.mode)
            desc  = request.POST.get(f'desc_{port.pk}', port.description)
            active = f'active_{port.pk}' in request.POST
            vlan_ids = request.POST.getlist(f'vlans_{port.pk}')
            tagged_ids = request.POST.getlist(f'tagged_{port.pk}')

            port.mode = mode
            port.description = desc
            port.is_active = active
            port.save(update_fields=['mode', 'description', 'is_active'])

            PortVLANAssignment.objects.filter(port=port).delete()
            for vid in vlan_ids:
                vid = int(vid)
                if vid in vlans_all:
                    PortVLANAssignment.objects.create(
                        port=port, vlan=vlans_all[vid],
                        is_tagged=(str(vid) in tagged_ids)
                    )
            updated += 1
        messages.success(request, f'{updated} puertos actualizados.')
        return redirect('network:switch_detail', pk=switch.pk)
    return redirect('network:switch_detail', pk=switch.pk)


# ── VLANs ─────────────────────────────────────────────────────────────────────
@login_required
def vlan_list(request):
    vlans = VLAN.objects.annotate(
        num_ports=Count('port_assignments')
    ).order_by('vlan_id')
    return render(request, 'network/vlan_list.html', {'vlans': vlans})


@login_required
def vlan_create(request):
    form = VLANForm(request.POST or None)
    if form.is_valid():
        vlan = form.save()
        messages.success(request, f'VLAN {vlan.vlan_id} — {vlan.name} creada.')
        return redirect('network:vlan_list')
    return render(request, 'network/vlan_form.html', {'form': form, 'title': 'Nueva VLAN'})


@login_required
def vlan_update(request, pk):
    vlan = get_object_or_404(VLAN, pk=pk)
    form = VLANForm(request.POST or None, instance=vlan)
    if form.is_valid():
        form.save()
        messages.success(request, f'VLAN {vlan.vlan_id} actualizada.')
        return redirect('network:vlan_list')
    return render(request, 'network/vlan_form.html', {'form': form, 'title': f'Editar VLAN {vlan.vlan_id}', 'vlan': vlan})


@login_required
def vlan_delete(request, pk):
    vlan = get_object_or_404(VLAN, pk=pk)
    if request.method == 'POST':
        vlan.delete()
        messages.success(request, 'VLAN eliminada.')
        return redirect('network:vlan_list')
    return render(request, 'network/vlan_confirm_delete.html', {'vlan': vlan})


# ── QR público (sin login) ────────────────────────────────────────────────────
def switch_qr_view(request, pk):
    """Vista pública que se muestra al escanear el QR del switch."""
    switch = get_object_or_404(
        Switch.objects.prefetch_related('ports__vlan_assignments__vlan'), pk=pk
    )
    copper_ports = switch.ports.filter(port_type='copper').order_by('port_number')
    sfp_ports    = switch.ports.filter(port_type__in=['sfp','sfp+']).order_by('port_number')
    vlans_usadas = VLAN.objects.filter(
        port_assignments__port__switch=switch
    ).distinct().order_by('vlan_id')
    return render(request, 'network/switch_qr_public.html', {
        'switch': switch,
        'copper_ports': copper_ports,
        'sfp_ports': sfp_ports,
        'vlans_usadas': vlans_usadas,
    })


# ── API ───────────────────────────────────────────────────────────────────────
@login_required
def api_switch_search(request):
    q = request.GET.get('q', '').strip()
    if len(q) < 2:
        return JsonResponse({'results': []})
    results = Switch.objects.filter(
        Q(name__icontains=q) | Q(ip_address__icontains=q) | Q(location__icontains=q)
    ).values('pk', 'name', 'ip_address', 'location', 'status')[:8]
    return JsonResponse({'results': list(results)})


# ─────────────────────────────────────────────────────────────────────────────
# Sincronización SSH — TP-Link JetStream T2600G
# ─────────────────────────────────────────────────────────────────────────────

def _ssh_run_commands(ip, username, password, port, commands):
    """Conecta al switch via expect. Funciona con TP-Link T2600G legacy."""
    import subprocess, tempfile, os

    # Escapar caracteres especiales tcl
    pwd = password
    for ch, rep in [('\\','\\\\'),('$','\\$'),('[','\\['),
                    (']','\\]'),('"','\\"'),("'", "\\'")]:
        pwd = pwd.replace(ch, rep)

    # Construir bloques send/expect por cada comando
    cmd_block = ''
    for cmd in commands:
        cmd_block += f'send "{cmd}\\r"\nexpect "#"\n'

    script = (
        "#!/usr/bin/expect\n"
        "set timeout 20\n"
        "log_user 1\n"
        f"spawn /usr/bin/ssh \\\n"
        "  -oKexAlgorithms=+diffie-hellman-group1-sha1 \\\n"
        "  -oHostKeyAlgorithms=+ssh-dss \\\n"
        "  -oCiphers=+aes128-cbc,aes192-cbc,aes256-cbc,3des-cbc \\\n"
        "  -oStrictHostKeyChecking=no \\\n"
        f"  -p{port} \\\n"
        f"  {username}@{ip}\n"
        "expect \"assword:\"\n"
        f"send \"{pwd}\\r\"\n"
        "expect {\n"
        "    \">\" { send \"enable\\r\" }\n"
        "    \"#\" { }\n"
        "    timeout { exit 1 }\n"
        "}\n"
        "expect \"#\"\n"
        + cmd_block +
        "send \"logout\\r\"\n"
        "expect eof\n"
    )

    tmp = tempfile.NamedTemporaryFile(mode='w', suffix='.exp', delete=False)
    tmp.write(script)
    tmp.close()
    os.chmod(tmp.name, 0o700)

    try:
        proc = subprocess.Popen(
            ['/usr/bin/expect', tmp.name],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        full_output, _ = proc.communicate(timeout=180)
        full = full_output.decode('utf-8', errors='ignore')

        if not full.strip():
            return {}, 'Sin respuesta del switch'

        # Parsear salida por comando
        output = {}
        for cmd in commands:
            idx = full.find(cmd)
            if idx != -1:
                next_idx = len(full)
                for other in commands:
                    ni = full.find(other, idx + len(cmd) + 1)
                    if ni != -1 and ni < next_idx:
                        next_idx = ni
                output[cmd] = full[idx:next_idx]
            else:
                output[cmd] = full

        return output, None

    except subprocess.TimeoutExpired:
        proc.kill()
        return {}, 'Timeout al conectar (90s)'
    except Exception as e:
        return {}, str(e)
    finally:
        try:
            os.unlink(tmp.name)
        except Exception:
            pass

def _parse_running_config(config_text):
    """
    Parsea el running-config del TP-Link T2600G.
    Retorna dict: {port_label: {vlans: [id,...], tagged: [id,...], pvid: id, mode: str}}
    """
    import re
    ports = {}
    current_port = None

    for line in config_text.splitlines():
        line = line.strip()

        # Detectar bloque de interface
        m = re.match(r'interface gigabitEthernet (\d+/\d+/\d+)', line, re.IGNORECASE)
        if m:
            current_port = f'Gi{m.group(1)}'
            ports[current_port] = {'vlans': [], 'tagged': [], 'pvid': 1, 'mode': 'access'}
            continue

        if line == '#' or line == 'end':
            current_port = None
            continue

        if current_port:
            # switchport general allowed vlan 198 untagged
            m = re.match(r'switchport general allowed vlan ([\d,]+)\s+(tagged|untagged)', line)
            if m:
                vlan_ids = [int(v.strip()) for v in m.group(1).split(',') if v.strip().isdigit()]
                tagged = m.group(2) == 'tagged'
                ports[current_port]['vlans'].extend(vlan_ids)
                if tagged:
                    ports[current_port]['tagged'].extend(vlan_ids)
                    ports[current_port]['mode'] = 'trunk'
                continue

            # switchport pvid 198
            m = re.match(r'switchport pvid (\d+)', line)
            if m:
                ports[current_port]['pvid'] = int(m.group(1))
                continue

            # no switchport general allowed vlan 1
            m = re.match(r'no switchport general allowed vlan (\d+)', line)
            if m:
                vid = int(m.group(1))
                if vid in ports[current_port]['vlans']:
                    ports[current_port]['vlans'].remove(vid)

    return ports


def _parse_vlan_table(vlan_text):
    """Parsea 'show vlan'. Retorna [{id, name}, ...]"""
    import re
    vlans = []
    for line in vlan_text.splitlines():
        m = re.match(r'^\s*(\d+)\s+(\S+)\s+(active|inactive)', line)
        if m:
            vlans.append({'id': int(m.group(1)), 'name': m.group(2)})
    return vlans


def _parse_mac_table(mac_text):
    """
    Parsea 'show mac address-table'.
    Retorna {port_label: [{'mac': str, 'vlan': int}, ...]}
    """
    import re
    ports = {}
    for line in mac_text.splitlines():
        m = re.match(
            r'\s*([0-9a-f:]{17})\s+(\d+)\s+(Gi\S+)\s+\w+',
            line, re.IGNORECASE
        )
        if m:
            mac  = m.group(1).upper()
            vlan = int(m.group(2))
            port = m.group(3)
            if port not in ports:
                ports[port] = []
            ports[port].append({'mac': mac, 'vlan': vlan})
    return ports


def _parse_interface_status(status_text):
    """
    Parsea 'show interface status'.
    Retorna {port_label: {link, speed, duplex, flowctrl, medium}}
    """
    import re
    ports = {}
    for line in status_text.splitlines():
        m = re.match(
            r'\s*(Gi\d+/\d+/\d+)\s+(LinkUp|LinkDown)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)',
            line
        )
        if m:
            na = lambda v: '' if v == 'N/A' else v
            ports[m.group(1)] = {
                'link':     m.group(2) == 'LinkUp',
                'speed':    na(m.group(3)),
                'duplex':   na(m.group(4)),
                'flowctrl': na(m.group(5)),
                'medium':   m.group(6),  # Copper o Fiber
            }
    return ports


def _parse_system_info(info_text):
    """Parsea 'show system-info'. Retorna dict con info del sistema."""
    info = {}
    for line in info_text.splitlines():
        if ' - ' in line:
            parts = line.split(' - ', 1)
            key = parts[0].strip()
            val = parts[1].strip()
            info[key] = val
    return info


@login_required
@admin_required
def switch_sync(request, pk):
    """Sincroniza el switch via SSH — lee VLANs y estado de puertos."""
    from django.utils import timezone as tz
    switch = get_object_or_404(Switch, pk=pk)

    if not switch.ssh_username or not switch.ssh_password:
        messages.error(request, 'Configura las credenciales SSH del switch primero.')
        return redirect('network:switch_update', pk=pk)

    if not switch.ip_address:
        messages.error(request, 'El switch no tiene IP configurada.')
        return redirect('network:switch_detail', pk=pk)

    log_lines = [f'Iniciando sincronización SSH — {switch.ip_address}']

    # Ejecutar comandos
    commands = ['show running-config', 'show interface status', 'show system-info', 'show vlan', 'show mac address-table']
    log_lines.append(f'Conectando a {switch.ip_address}:{switch.ssh_port} como {switch.ssh_username}...')

    output, error = _ssh_run_commands(
        switch.ip_address, switch.ssh_username, switch.ssh_password,
        switch.ssh_port, commands
    )

    if error:
        switch.sync_status = 'error'
        switch.sync_log    = f'Error de conexión: {error}'
        switch.last_sync   = tz.now()
        switch.save(update_fields=['sync_status', 'sync_log', 'last_sync'])
        messages.error(request, f'Error SSH: {error}')
        return redirect('network:switch_detail', pk=pk)

    log_lines.append('✓ Conexión SSH exitosa')

    # ── Parsear system-info ───────────────────────────────────────────────────
    sys_info = _parse_system_info(output.get('show system-info', ''))
    if sys_info.get('System Name'):
        switch.hostname = sys_info['System Name']
    if sys_info.get('Mac Address'):
        switch.mac_address = sys_info['Mac Address']
    if sys_info.get('Serial Number'):
        switch.serial_number = sys_info['Serial Number']
    if sys_info.get('Software Version'):
        switch.firmware = sys_info['Software Version']
    log_lines.append(f'✓ Info del sistema: {sys_info.get("System Name","?")} — FW {sys_info.get("Software Version","?")}')

    # ── Parsear VLANs ─────────────────────────────────────────────────────────
    vlan_list = _parse_vlan_table(output.get('show vlan', ''))
    vlans_created = 0
    vlan_map = {}  # id -> VLAN object

    for v in vlan_list:
        if v['id'] == 1:
            vlan_map[1] = None
            continue
        vlan_obj, created = VLAN.objects.get_or_create(
            vlan_id=v['id'],
            defaults={'name': v['name'], 'is_active': True}
        )
        if not created and vlan_obj.name != v['name']:
            vlan_obj.name = v['name']
            vlan_obj.save(update_fields=['name'])
        vlan_map[v['id']] = vlan_obj
        if created:
            vlans_created += 1

    log_lines.append(f'✓ VLANs: {len(vlan_list)} encontradas, {vlans_created} nuevas creadas')

    # ── Parsear running-config (puertos + VLANs) ──────────────────────────────
    port_config = _parse_running_config(output.get('show running-config', ''))

    # ── Parsear estado de interfaces ──────────────────────────────────────────
    port_status = _parse_interface_status(output.get('show interface status', ''))
    mac_table   = _parse_mac_table(output.get('show mac address-table', ''))

    ports_updated = 0
    for port_label, cfg in port_config.items():
        # Determinar número de puerto
        import re
        m = re.search(r'(\d+)$', port_label)
        if not m:
            continue
        port_num = int(m.group(1))

        # Determinar tipo
        # port_label del modelo es 'Gi1' pero el switch usa 'Gi1/0/1'
        full_label = f'Gi1/0/{port_num}'
        status = port_status.get(full_label, port_status.get(port_label, {}))
        medium = status.get('medium', 'Copper')
        port_type = 'sfp' if medium == 'Fiber' else 'copper'

        # Obtener o crear puerto
        port_obj, _ = SwitchPort.objects.get_or_create(
            switch=switch,
            port_number=port_num,
            defaults={'port_type': port_type, 'description': port_label}
        )

        # Actualizar estado
        link_up  = status.get('link', False)
        speed    = status.get('speed', '')
        mode     = cfg.get('mode', 'access')

        port_obj.port_type  = port_type
        port_obj.mode       = mode
        port_obj.is_active  = link_up
        port_obj.speed      = speed
        port_obj.duplex     = status.get('duplex', '')
        port_obj.flowctrl   = status.get('flowctrl', '')
        port_obj.medium     = status.get('medium', 'Copper')
        port_obj.description = port_label

        # Dispositivos conectados desde MAC table
        macs_in_port = mac_table.get(full_label, mac_table.get(port_label, []))
        if macs_in_port:
            # Filtrar MACs del mismo switch (troncales)
            access_macs = [m for m in macs_in_port if len(macs_in_port) == 1 or mode == 'access']
            if access_macs:
                port_obj.connected_mac = access_macs[0]['mac']
                if not port_obj.connected_device:
                    port_obj.connected_device = f'MAC: {access_macs[0]["mac"]}'
            mac_count = len(macs_in_port)
            if mode == 'trunk' and mac_count > 0 and not port_obj.connected_device:
                port_obj.connected_device = f'Enlace trunk ({mac_count} MACs)'

        port_obj.save(update_fields=['port_type','mode','is_active','speed','duplex','flowctrl','medium','description','connected_mac','connected_device'])

        # Actualizar asignaciones VLAN
        PortVLANAssignment.objects.filter(port=port_obj).delete()
        for vid in cfg.get('vlans', []):
            vlan_obj = vlan_map.get(vid)
            if vlan_obj:
                is_tagged = vid in cfg.get('tagged', [])
                PortVLANAssignment.objects.create(
                    port=port_obj, vlan=vlan_obj, is_tagged=is_tagged
                )

        ports_updated += 1

    log_lines.append(f'✓ Puertos: {ports_updated} actualizados')
    ports_up   = sum(1 for s in port_status.values() if s.get('link'))
    ports_down = sum(1 for s in port_status.values() if not s.get('link'))
    total_macs = sum(len(v) for v in mac_table.values())
    log_lines.append(f'✓ Estado: {ports_up} activos, {ports_down} inactivos')
    log_lines.append(f'✓ MAC address table: {total_macs} entradas detectadas')

    # ── Guardar resultado ─────────────────────────────────────────────────────
    switch.last_sync  = tz.now()
    switch.sync_status = 'ok'
    switch.sync_log   = '\n'.join(log_lines)
    switch.save(update_fields=[
        'hostname', 'mac_address', 'serial_number', 'firmware',
        'last_sync', 'sync_status', 'sync_log'
    ])

    messages.success(request,
        f'✓ Switch sincronizado: {ports_updated} puertos, {len(vlan_list)} VLANs.')
    return redirect('network:switch_detail', pk=pk)


@login_required
def switch_sync_log(request, pk):
    """Ver log de la última sincronización."""
    switch = get_object_or_404(Switch, pk=pk)
    return render(request, 'network/switch_sync_log.html', {'switch': switch})
