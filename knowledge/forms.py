from django import forms
from .models import Article
class ArticleForm(forms.ModelForm):
    class Meta:
        model = Article
        fields = ['title','content','category','tags','is_published']
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for n,f in self.fields.items():
            if isinstance(f.widget, forms.Textarea): f.widget.attrs.update({'class':'form-control','rows':10})
            elif isinstance(f.widget, forms.Select): f.widget.attrs['class'] = 'form-select'
            elif isinstance(f.widget, forms.CheckboxInput): pass
            else: f.widget.attrs['class'] = 'form-control'
