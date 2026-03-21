from django import forms
from .models import Switch, SwitchPort, VLAN, PortVLANAssignment


class SwitchForm(forms.ModelForm):
    class Meta:
        model  = Switch
        fields = [
            'name', 'hostname', 'ip_address', 'mac_address', 'serial_number',
            'brand', 'model', 'firmware', 'total_ports', 'total_sfp',
            'location', 'building', 'floor', 'rack', 'rack_unit',
            'status', 'installed_at', 'notes',
            'ssh_username', 'ssh_password', 'ssh_port',
        ]
        widgets = {
            'installed_at': forms.DateInput(attrs={'type': 'date'}),
            'notes': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs['class'] = 'form-select'
            elif isinstance(field.widget, forms.Textarea):
                field.widget.attrs['class'] = 'form-control'
            else:
                field.widget.attrs['class'] = 'form-control'


class VLANForm(forms.ModelForm):
    class Meta:
        model  = VLAN
        fields = ['vlan_id', 'name', 'subnet', 'gateway', 'description', 'color', 'is_active']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'color': forms.TextInput(attrs={'type': 'color'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs['class'] = 'form-select'
            elif isinstance(field.widget, forms.Textarea):
                field.widget.attrs['class'] = 'form-control'
            else:
                field.widget.attrs['class'] = 'form-control'


class SwitchPortForm(forms.ModelForm):
    vlans = forms.ModelMultipleChoiceField(
        queryset=VLAN.objects.filter(is_active=True),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label='VLANs asignadas'
    )
    tagged_vlans = forms.ModelMultipleChoiceField(
        queryset=VLAN.objects.filter(is_active=True),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label='VLANs Tagged (trunk)'
    )

    class Meta:
        model  = SwitchPort
        fields = [
            'mode', 'description', 'connected_device', 'connected_mac',
            'speed', 'is_active', 'is_uplink', 'native_vlan', 'notes',
        ]
        widgets = {'notes': forms.Textarea(attrs={'rows': 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name in ('vlans', 'tagged_vlans'):
                continue
            if isinstance(field.widget, forms.Select):
                field.widget.attrs['class'] = 'form-select'
            elif isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs['class'] = 'form-check-input'
            else:
                field.widget.attrs['class'] = 'form-control'
        # Pre-cargar VLANs asignadas
        if self.instance.pk:
            assigned = PortVLANAssignment.objects.filter(port=self.instance)
            self.fields['vlans'].initial = [a.vlan_id for a in assigned]
            self.fields['tagged_vlans'].initial = [a.vlan_id for a in assigned if a.is_tagged]

    def save(self, commit=True):
        port = super().save(commit=commit)
        if commit and self.instance.pk:
            vlans        = self.cleaned_data.get('vlans', [])
            tagged_vlans = self.cleaned_data.get('tagged_vlans', [])
            # Eliminar asignaciones anteriores
            PortVLANAssignment.objects.filter(port=port).delete()
            # Crear nuevas
            for vlan in vlans:
                PortVLANAssignment.objects.create(
                    port=port, vlan=vlan,
                    is_tagged=(vlan in tagged_vlans)
                )
        return port
