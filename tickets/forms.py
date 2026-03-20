from django import forms
from .models import Ticket, TicketComment, ServiceCatalog, TechnicianSpecialty

class TicketForm(forms.ModelForm):
    class Meta:
        model = Ticket
        fields = ['title','description','category','priority','equipment','assigned_to','service_catalog']
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['service_catalog'].queryset = ServiceCatalog.objects.filter(is_active=True)
        self.fields['service_catalog'].required = False
        for n,f in self.fields.items():
            if isinstance(f.widget, forms.Select): f.widget.attrs['class'] = 'form-select'
            elif isinstance(f.widget, forms.Textarea): f.widget.attrs.update({'class':'form-control','rows':4})
            else: f.widget.attrs['class'] = 'form-control'

class CommentForm(forms.ModelForm):
    class Meta:
        model = TicketComment
        fields = ['content','is_internal']
        widgets = {'content': forms.Textarea(attrs={'class':'form-control','rows':3})}

class ServiceCatalogForm(forms.ModelForm):
    class Meta:
        model = ServiceCatalog
        fields = ['name','description','category','icon','estimated_hours','sla_hours','default_priority','is_active','sort_order','requires_equipment']
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for n,f in self.fields.items():
            if isinstance(f.widget, forms.Select): f.widget.attrs['class'] = 'form-select'
            elif isinstance(f.widget, forms.CheckboxInput): pass
            else: f.widget.attrs['class'] = 'form-control'

class TechnicianSpecialtyForm(forms.ModelForm):
    class Meta:
        model = TechnicianSpecialty
        fields = ['technician','service_catalog','proficiency_level','is_available','max_concurrent_tickets']
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from accounts.models import User
        self.fields['technician'].queryset = User.objects.filter(role__in=['admin','support_engineer'], is_active=True)
        for n,f in self.fields.items():
            if isinstance(f.widget, forms.Select): f.widget.attrs['class'] = 'form-select'
            elif isinstance(f.widget, forms.CheckboxInput): pass
            else: f.widget.attrs['class'] = 'form-control'
