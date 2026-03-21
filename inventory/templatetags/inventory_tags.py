from django import template
register = template.Library()

@register.filter
def get_field_value(obj, field_name):
    """{{ equipment|get_field_value:field_name }}"""
    val = getattr(obj, field_name, None)
    if val is None:
        return ''
    return str(val)
