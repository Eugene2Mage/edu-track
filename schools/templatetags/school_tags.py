from django import template

register = template.Library()


@register.filter
def field_value(instance, field_name):
    display_method = getattr(instance, f'get_{field_name}_display', None)
    if display_method:
        return display_method()
    value = getattr(instance, field_name, '')
    return value if value is not None else ''


@register.filter
def field_label(field_name):
    if field_name == 'is_active':
        return 'Status'
    return field_name.replace('_', ' ').title()
