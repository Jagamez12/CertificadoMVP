from django.contrib import admin
from .models import EventoSolemnidad, SolicitudSolemnidad, SoporteSolemnidad


class SoporteSolemnidadInline(admin.TabularInline):
    model = SoporteSolemnidad
    extra = 0


@admin.register(SolicitudSolemnidad)
class SolicitudSolemnidadAdmin(admin.ModelAdmin):
    list_display = ("radicado", "solicitante_nombre", "fallecido_nombre", "condicion_solemnidad", "solicita_inhumacion", "estado", "creada_en")
    list_filter = ("estado", "condicion_solemnidad", "solicita_inhumacion")
    search_fields = ("radicado", "solicitante_nombre", "solicitante_numero_documento", "fallecido_nombre")
    inlines = [SoporteSolemnidadInline]


admin.site.register(SoporteSolemnidad)
admin.site.register(EventoSolemnidad)
