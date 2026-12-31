from django import template
register = template.Library()

@register.filter
def get_item(diccionario, clave):
    return diccionario.get(clave)

@register.filter
def es_funeraria(user):
    if not user or not user.is_authenticated:
        return False
    return user.is_superuser or user.groups.filter(name="Funeraria").exists()

@register.filter
def estado_clase(estado):
    return {
        "RADICADA": "info",
        "EN_REVISION": "warning",
        "OBSERVADA": "danger",
        "DOCS_RECHAZADOS": "danger",
        "RECHAZADA": "danger",
        "PENDIENTE_DADIS": "warning",
        "APROBADA_DADIS": "info",
        "PENDIENTE_PAGO": "warning",
        "PAGADA": "success",
        "EXPEDIDA": "success",
        "EN_FUNERARIA": "info",
        "PENDIENTE_FIRMA": "warning",
        "FIRMADA": "info",
        "FINALIZADA": "success",
        "APROBADO": "success",
        "RECHAZADO": "danger",
        "PENDIENTE": "neutral",
        "BORRADOR": "neutral",
    }.get(estado, "neutral")
