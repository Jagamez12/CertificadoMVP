from django import template
register = template.Library()

@register.filter
def get_item(diccionario, clave):
    return diccionario.get(clave)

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
        "APROBADO": "success",
        "RECHAZADO": "danger",
        "PENDIENTE": "neutral",
        "BORRADOR": "neutral",
    }.get(estado, "neutral")
