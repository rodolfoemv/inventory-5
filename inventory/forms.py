from django import forms
from .models import Equipment, EquipmentPhoto, Assignment, Category, Location, Supplier

class EquipmentForm(forms.ModelForm):
    class Meta:
        model = Equipment
        fields = ['inventory_code','name','description','category','brand','model','serial_number',
                  'status','condition','location','location_text','assigned_department',
                  'supplier','purchase_date','purchase_price','warranty_expiry','invoice_number',
                  'photo','photo_back','photo_side','notes']
        labels = {
            'inventory_code':      'No. de Inventario',
            'name':                'Nombre del Equipo',
            'description':         'Descripción',
            'category':            'Categoría',
            'brand':               'Marca',
            'model':               'Modelo',
            'serial_number':       'No. de Serie',
            'status':              'Estado',
            'condition':           'Condición',
            'location':            'Ubicación (catálogo)',
            'location_text':       'Ubicación (texto libre)',
            'assigned_department': 'Departamento Asignado',
            'supplier':            'Proveedor',
            'purchase_date':       'Fecha de Compra',
            'purchase_price':      'Precio de Compra',
            'warranty_expiry':     'Vencimiento de Garantía',
            'invoice_number':      'No. de Factura',
            'photo':               'Foto Frontal del Equipo',
            'photo_back':          'Foto Trasera del Equipo',
            'photo_side':          'Foto Lateral / Completo',
            'notes':               'Notas u Observaciones',
        }
        widgets = {
            'purchase_date':   forms.DateInput(attrs={'type':'date','class':'form-control'}),
            'warranty_expiry': forms.DateInput(attrs={'type':'date','class':'form-control'}),
            'description':     forms.Textarea(attrs={'class':'form-control','rows':3}),
            'notes':           forms.Textarea(attrs={'class':'form-control','rows':3}),
        }
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for n,f in self.fields.items():
            if n not in ('purchase_date','warranty_expiry','description','notes'):
                if isinstance(f.widget, forms.Select): f.widget.attrs['class'] = 'form-select'
                elif isinstance(f.widget, forms.FileInput):
                    f.widget.attrs.update({'class':'form-control','accept':'image/*','capture':'environment'})
                else: f.widget.attrs['class'] = 'form-control'

class EquipmentSearchForm(forms.Form):
    q = forms.CharField(required=False, widget=forms.TextInput(attrs={'class':'form-control','placeholder':'Buscar por inventario, marca, modelo o serie...'}))
    status = forms.ChoiceField(choices=[('','Todos los estados')]+list(Equipment.Status.choices), required=False, widget=forms.Select(attrs={'class':'form-select'}))
    brand = forms.CharField(required=False, widget=forms.Select(attrs={'class':'form-select'}))

class AssignmentForm(forms.ModelForm):
    class Meta:
        model = Assignment
        fields = ['new_user','assigned_to_name','department','location','reason','notes']
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['new_user'].required = False
        self.fields['new_user'].label = 'Usuario del sistema'
        self.fields['assigned_to_name'].label = 'O nombre manual'
        for n,f in self.fields.items():
            if isinstance(f.widget, forms.Select): f.widget.attrs['class'] = 'form-select'
            elif isinstance(f.widget, forms.Textarea): f.widget.attrs.update({'class':'form-control','rows':3})
            else: f.widget.attrs['class'] = 'form-control'

class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ['name','description','icon']
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values(): f.widget.attrs['class'] = 'form-control'

class LocationForm(forms.ModelForm):
    class Meta:
        model = Location
        fields = ['name','building','floor','room','description']
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values(): f.widget.attrs['class'] = 'form-control'

class SupplierForm(forms.ModelForm):
    class Meta:
        model = Supplier
        fields = ['name','contact_person','email','phone','address','notes']
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values(): f.widget.attrs['class'] = 'form-control'
