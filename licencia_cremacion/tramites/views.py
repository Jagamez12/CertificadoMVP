from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET

from .certificados import generar_certificado
from .forms import (
    ConsultaForm,
    FallecidoForm,
    IdentidadForm,
    LicenciasDetallesForm,
    MetodoForm,
    ObservacionForm,
    ResumenForm,
    SoportesForm,
    VerificacionForm,
)
from .models import EventoRevision, LicenciaTipo, Solicitud, Soporte

PASOS = [
    {"numero": 1, "titulo": "Acerca del trámite", "corto": "Información general"},
    {"numero": 2, "titulo": "Datos del solicitante", "corto": "Identificación y contacto"},
    {"numero": 3, "titulo": "Método de validación", "corto": "Canal de contacto"},
    {"numero": 4, "titulo": "Verificación", "corto": "Código de seguridad"},
    {"numero": 5, "titulo": "Datos del fallecido", "corto": "Información general"},
    {"numero": 6, "titulo": "Selección de licencias", "corto": "Trámites y datos adicionales"},
    {"numero": 7, "titulo": "Soportes en PDF", "corto": "Documentos obligatorios"},
    {"numero": 8, "titulo": "Resumen del trámite", "corto": "Revisión y envío"},
]

TOTAL_PASOS = len(PASOS)


def staff_required(view):
    return user_passes_test(lambda u: u.is_active and u.is_staff, login_url="funcionario_login")(view)


def solicitud_borrador(request):
    uid = request.session.get("solicitud_uuid")
    if not uid:
        return None
    return Solicitud.objects.filter(uuid=uid, estado=Solicitud.Estado.BORRADOR).first()


def home(request):
    LicenciaTipo.asegurar_catalogo()
    return render(request, "tramites/home.html", {"catalogo_licencias": LicenciaTipo.objects.all()})


def tramite(request, paso=1):
    if paso not in range(1, TOTAL_PASOS + 1):
        raise Http404
    LicenciaTipo.asegurar_catalogo()
    solicitud = solicitud_borrador(request)

    if paso > 1 and not solicitud:
        messages.info(request, "Inicia el trámite para continuar.")
        return redirect("tramite")
    if solicitud and paso > solicitud.paso_maximo:
        return redirect("tramite_paso", solicitud.paso_maximo)

    if request.method == "POST":
        if paso == 1:
            if not solicitud:
                solicitud = Solicitud.objects.create()
                request.session["solicitud_uuid"] = str(solicitud.uuid)
            solicitud.avanzar(1)
            return redirect("tramite_paso", 2)

        if paso == 2:
            form = IdentidadForm(request.POST, instance=solicitud)
        elif paso == 3:
            form = MetodoForm(request.POST, instance=solicitud)
        elif paso == 4:
            form = VerificacionForm(request.POST)
        elif paso == 5:
            form = FallecidoForm(request.POST, instance=solicitud)
        elif paso == 6:
            form = LicenciasDetallesForm(request.POST, solicitud=solicitud)
        elif paso == 7:
            form = SoportesForm(request.POST, request.FILES, solicitud=solicitud)
        else:
            form = ResumenForm(request.POST)

        if form.is_valid():
            if paso in (2, 3, 5):
                form.save()
                if paso == 5:
                    solicitud.soportes.exclude(tipo__in=solicitud.soportes_requeridos).delete()
            elif paso == 4:
                solicitud.identidad_verificada = True
                solicitud.save(update_fields=["identidad_verificada", "actualizada_en"])
            elif paso == 6:
                form.save()
                solicitud.soportes.exclude(tipo__in=solicitud.soportes_requeridos).delete()
            elif paso == 7:
                for tipo in solicitud.soportes_requeridos:
                    archivo = form.cleaned_data.get(tipo)
                    if archivo:
                        anterior = Soporte.objects.filter(solicitud=solicitud, tipo=tipo).first()
                        if anterior:
                            anterior.archivo.delete(save=False)
                            anterior.delete()
                        Soporte.objects.create(solicitud=solicitud, tipo=tipo, archivo=archivo, nombre_original=archivo.name)
                if "guardar" in request.POST:
                    messages.success(request, "Soportes guardados correctamente.")
                    return redirect("tramite_paso", 7)
                if not solicitud.soportes_completos:
                    form.add_error(None, "Carga todos los soportes obligatorios antes de continuar.")
                else:
                    solicitud.avanzar(7)
                    return redirect("tramite_paso", 8)
            elif paso == 8:
                if not solicitud.identidad_verificada or not solicitud.soportes_completos:
                    messages.error(request, "El expediente está incompleto. Revisa los pasos anteriores.")
                    return redirect("tramite_paso", solicitud.paso_maximo)
                if not solicitud.licencias.exists():
                    cremacion = LicenciaTipo.objects.filter(codigo=LicenciaTipo.Codigo.CREMACION).first()
                    if cremacion:
                        solicitud.licencias.add(cremacion)
                solicitud.acepta_tratamiento = form.cleaned_data["acepta_tratamiento"]
                solicitud.declara_veracidad = form.cleaned_data["declara_veracidad"]
                solicitud.save(update_fields=["acepta_tratamiento", "declara_veracidad", "actualizada_en"])
                solicitud.radicar()
                request.session.pop("solicitud_uuid", None)
                return redirect("confirmacion", solicitud.uuid)

            if paso < 7:
                solicitud.avanzar(paso)
                return redirect("tramite_paso", paso + 1)
    else:
        if paso == 2:
            form = IdentidadForm(instance=solicitud)
        elif paso == 3:
            form = MetodoForm(instance=solicitud)
        elif paso == 4:
            form = VerificacionForm()
        elif paso == 5:
            form = FallecidoForm(instance=solicitud)
        elif paso == 6:
            form = LicenciasDetallesForm(solicitud=solicitud)
        elif paso == 7:
            form = SoportesForm(solicitud=solicitud)
        elif paso == 8:
            form = ResumenForm(initial={"acepta_tratamiento": solicitud.acepta_tratamiento, "declara_veracidad": solicitud.declara_veracidad})
        else:
            form = None

    soportes = {s.tipo: s for s in solicitud.soportes.all()} if solicitud else {}
    return render(request, "tramites/wizard.html", {
        "paso": paso,
        "total_pasos": TOTAL_PASOS,
        "paso_info": PASOS[paso - 1],
        "pasos": PASOS,
        "solicitud": solicitud,
        "form": form,
        "soportes": soportes,
        "catalogo_licencias": LicenciaTipo.objects.all(),
        "progreso": round((paso - 1) / TOTAL_PASOS * 100),
    })


def confirmacion(request, uuid):
    solicitud = get_object_or_404(Solicitud, uuid=uuid)
    if solicitud.estado == Solicitud.Estado.BORRADOR:
        raise Http404
    return render(request, "tramites/confirmacion.html", {"solicitud": solicitud})


def consulta(request):
    form = ConsultaForm(request.POST or None)
    solicitud = None
    if request.method == "POST" and form.is_valid():
        solicitud = Solicitud.objects.exclude(estado=Solicitud.Estado.BORRADOR).filter(
            radicado__iexact=form.cleaned_data["radicado"].strip(),
            solicitante_numero_documento__iexact=form.cleaned_data["documento"].strip(),
        ).first()
        if solicitud:
            request.session["consulta_uuid"] = str(solicitud.uuid)
        else:
            request.session.pop("consulta_uuid", None)
            form.add_error(None, "No encontramos una solicitud con esos datos. Verifica el radicado y el documento.")
    return render(request, "tramites/consulta.html", {"form": form, "solicitud": solicitud})


def certificado_ciudadano(request, codigo=None):
    uid = request.session.get("consulta_uuid")
    solicitud = Solicitud.objects.filter(uuid=uid, estado=Solicitud.Estado.EXPEDIDA).first() if uid else None
    if not solicitud:
        raise Http404
    if codigo and codigo not in solicitud.codigos_licencias:
        raise Http404
    sufijo = f"-{codigo}" if codigo else ""
    return FileResponse(
        generar_certificado(solicitud, codigo_licencia=codigo),
        as_attachment=True,
        filename=f"{solicitud.numero_certificado}{sufijo}.pdf",
        content_type="application/pdf",
    )


@staff_required
def funcionario_dashboard(request):
    solicitudes = Solicitud.objects.exclude(estado=Solicitud.Estado.BORRADOR).prefetch_related("licencias")
    estado = request.GET.get("estado", "")
    licencia_filtro = request.GET.get("licencia", "")
    busqueda = request.GET.get("q", "").strip()
    if estado in Solicitud.Estado.values and estado != Solicitud.Estado.BORRADOR:
        solicitudes = solicitudes.filter(estado=estado)
    if licencia_filtro in LicenciaTipo.Codigo.values:
        solicitudes = solicitudes.filter(licencias__codigo=licencia_filtro)
    if busqueda:
        solicitudes = solicitudes.filter(
            Q(radicado__icontains=busqueda)
            | Q(solicitante_nombre__icontains=busqueda)
            | Q(solicitante_numero_documento__icontains=busqueda)
            | Q(fallecido_nombre__icontains=busqueda)
        )
    paginator = Paginator(solicitudes.distinct(), 12)
    pagina = paginator.get_page(request.GET.get("page"))
    base = Solicitud.objects.exclude(estado=Solicitud.Estado.BORRADOR)
    stats = {
        "total": base.count(),
        "pendientes": base.filter(estado=Solicitud.Estado.RADICADA).count(),
        "revision": base.filter(estado=Solicitud.Estado.EN_REVISION).count(),
        "expedidas": base.filter(estado=Solicitud.Estado.EXPEDIDA).count(),
    }
    return render(
        request,
        "tramites/funcionario_dashboard.html",
        {
            "pagina": pagina,
            "stats": stats,
            "estados": Solicitud.Estado.choices,
            "licencias_choices": LicenciaTipo.Codigo.choices,
            "estado": estado,
            "licencia_filtro": licencia_filtro,
            "busqueda": busqueda,
        },
    )


@staff_required
def funcionario_detalle(request, pk):
    solicitud = get_object_or_404(Solicitud.objects.exclude(estado=Solicitud.Estado.BORRADOR), pk=pk)
    observacion_form = ObservacionForm(initial={"observaciones": solicitud.observaciones})

    if request.method == "POST":
        accion = request.POST.get("accion")
        if accion == "soporte":
            soporte = get_object_or_404(Soporte, pk=request.POST.get("soporte_id"), solicitud=solicitud)
            soporte.verificado = request.POST.get("verificado") == "1"
            soporte.observacion = request.POST.get("observacion", "").strip()[:300]
            soporte.revisado_en = timezone.now()
            soporte.save(update_fields=["verificado", "observacion", "revisado_en"])
            EventoRevision.objects.create(
                solicitud=solicitud,
                funcionario=request.user,
                accion="Soporte verificado" if soporte.verificado else "Soporte pendiente",
                detalle=soporte.get_tipo_display(),
            )
            messages.success(request, f"{soporte.get_tipo_display()}: revisión actualizada.")
        elif accion == "revision":
            solicitud.estado = Solicitud.Estado.EN_REVISION
            solicitud.revisada_por = request.user
            solicitud.save(update_fields=["estado", "revisada_por", "actualizada_en"])
            EventoRevision.objects.create(solicitud=solicitud, funcionario=request.user, accion="Revisión iniciada")
            messages.success(request, "La solicitud quedó asignada a tu revisión.")
        elif accion in ("observar", "rechazar"):
            observacion_form = ObservacionForm(request.POST)
            if observacion_form.is_valid():
                solicitud.observaciones = observacion_form.cleaned_data["observaciones"]
                es_rechazo = accion == "rechazar"
                solicitud.estado = Solicitud.Estado.RECHAZADA if es_rechazo else Solicitud.Estado.OBSERVADA
                solicitud.revisada_por = request.user
                solicitud.save(update_fields=["observaciones", "estado", "revisada_por", "actualizada_en"])
                EventoRevision.objects.create(
                    solicitud=solicitud,
                    funcionario=request.user,
                    accion="Solicitud rechazada" if es_rechazo else "Solicitud observada",
                    detalle=solicitud.observaciones,
                )
                if es_rechazo and hasattr(solicitud, "arriendo_relacionado"):
                    from arriendo.models import EventoArriendo, SolicitudArriendo

                    arriendo = solicitud.arriendo_relacionado
                    arriendo.estado = SolicitudArriendo.Estado.RECHAZADA
                    arriendo.motivo_rechazo = f"Licencia de inhumación DADIS rechazada: {solicitud.observaciones}"
                    arriendo.save(update_fields=["estado", "motivo_rechazo", "actualizada_en"])
                    EventoArriendo.objects.create(
                        solicitud=arriendo,
                        funcionario=request.user,
                        accion="Solicitud rechazada por DADIS",
                        detalle=arriendo.motivo_rechazo,
                    )
                messages.success(
                    request,
                    "La solicitud fue rechazada y se registró el motivo."
                    if es_rechazo
                    else "Se registraron las observaciones para el ciudadano.",
                )
        elif accion == "expedir":
            if solicitud.soportes_verificados:
                solicitud.estado = Solicitud.Estado.EXPEDIDA
                solicitud.expedida_en = timezone.now()
                solicitud.expedida_por = request.user
                solicitud.numero_certificado = f"CLC-{timezone.localdate().year}-{solicitud.id:06d}"
                solicitud.save(update_fields=["estado", "expedida_en", "expedida_por", "numero_certificado", "actualizada_en"])
                EventoRevision.objects.create(
                    solicitud=solicitud,
                    funcionario=request.user,
                    accion="Licencia(s) aprobada(s) y expedida(s)",
                    detalle=f"{solicitud.numero_certificado} ({solicitud.nombres_licencias})",
                )
                if hasattr(solicitud, "arriendo_relacionado"):
                    from arriendo.models import EventoArriendo, SolicitudArriendo

                    arriendo = solicitud.arriendo_relacionado
                    arriendo.estado = SolicitudArriendo.Estado.APROBADA_DADIS
                    arriendo.save(update_fields=["estado", "actualizada_en"])
                    EventoArriendo.objects.create(
                        solicitud=arriendo,
                        funcionario=request.user,
                        accion="Licencia de inhumación DADIS aprobada y ligada",
                        detalle=f"Certificado DADIS {solicitud.numero_certificado} listo para descarga.",
                    )
                messages.success(request, "Solicitud aprobada y licencia(s) expedida(s) correctamente. Ya están disponibles para descarga.")
                return redirect("funcionario_detalle", pk)
            messages.error(request, "No se puede aprobar: todos los soportes obligatorios deben estar cargados y verificados.")
        return redirect("funcionario_detalle", pk)

    return render(
        request,
        "tramites/funcionario_detalle.html",
        {
            "solicitud": solicitud,
            "soportes": solicitud.soportes.all(),
            "observacion_form": observacion_form,
            "eventos": solicitud.eventos.all()[:12],
        },
    )


@staff_required
@require_GET
def ver_soporte(request, pk, soporte_id):
    soporte = get_object_or_404(Soporte, pk=soporte_id, solicitud_id=pk)
    return FileResponse(soporte.archivo.open("rb"), content_type="application/pdf")


@staff_required
@require_GET
def certificado_funcionario(request, pk, codigo=None):
    solicitud = get_object_or_404(Solicitud, pk=pk, estado=Solicitud.Estado.EXPEDIDA)
    if codigo and codigo not in solicitud.codigos_licencias:
        raise Http404
    sufijo = f"-{codigo}" if codigo else ""
    return FileResponse(
        generar_certificado(solicitud, codigo_licencia=codigo),
        as_attachment=True,
        filename=f"{solicitud.numero_certificado}{sufijo}.pdf",
        content_type="application/pdf",
    )
