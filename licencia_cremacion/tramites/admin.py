from django.contrib import admin
from .models import (
    EventoRevision,
    ExhumacionDatos,
    LicenciaTipo,
    Solicitud,
    Soporte,
    TrasladoCenizasDatos,
    TrasladoRestosDatos,
)


class SoporteInline(admin.TabularInline):
    model = Soporte
    extra = 0


class ExhumacionInline(admin.StackedInline):
    model = ExhumacionDatos
    extra = 0


class TrasladoRestosInline(admin.StackedInline):
    model = TrasladoRestosDatos
    extra = 0


class TrasladoCenizasInline(admin.StackedInline):
    model = TrasladoCenizasDatos
    extra = 0


@admin.register(Solicitud)
class SolicitudAdmin(admin.ModelAdmin):
    list_display = ("radicado", "solicitante_nombre", "fallecido_nombre", "nombres_licencias", "estado", "creada_en")
    list_filter = ("estado", "tipo_fallecimiento", "licencias")
    search_fields = ("radicado", "solicitante_nombre", "solicitante_numero_documento", "fallecido_nombre")
    inlines = [ExhumacionInline, TrasladoRestosInline, TrasladoCenizasInline, SoporteInline]


admin.site.register(LicenciaTipo)
admin.site.register(Soporte)
admin.site.register(EventoRevision)
