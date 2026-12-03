from django.contrib import admin
from .models import EventoArriendo, SolicitudArriendo, SoporteArriendo


class SoporteArriendoInline(admin.TabularInline):
    model = SoporteArriendo
    extra = 0


@admin.register(SolicitudArriendo)
class SolicitudArriendoAdmin(admin.ModelAdmin):
    list_display = ("radicado", "solicitante_nombre", "fallecido_nombre", "cementerio", "tipo_elemento", "estado", "creada_en")
    list_filter = ("estado", "cementerio", "tipo_elemento")
    search_fields = ("radicado", "solicitante_nombre", "solicitante_numero_documento", "fallecido_nombre")
    inlines = [SoporteArriendoInline]


admin.site.register(SoporteArriendo)
admin.site.register(EventoArriendo)
