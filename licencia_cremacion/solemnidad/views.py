from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.core.files.base import ContentFile
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET

from tramites.models import LicenciaTipo, Solicitud, Soporte
from .certificados import generar_acta_solemnidad
from .forms import (
    ConsultaSolemnidadForm,
    EvidenciaFunerariaForm,
    FallecidoSolemnidadForm,
    FirmaDigitalForm,
    IdentidadSolemnidadForm,
    ImplementosEntregaForm,
    MetodoSolemnidadForm,
    RechazoSolemnidadForm,
    ResumenSolemnidadForm,
    SoportesSolemnidadForm,
    VerificacionSolemnidadForm,
)
from .models import EventoSolemnidad, SolicitudSolemnidad, SoporteSolemnidad

PASOS = [
    {"numero": 1, "titulo": "Acerca del servicio", "corto": "Solemnidad"},
    {"numero": 2, "titulo": "Datos del solicitante", "corto": "Identificación y contacto"},
    {"numero": 3, "titulo": "Método de validación", "corto": "Canal de contacto"},
    {"numero": 4, "titulo": "Verificación", "corto": "Código de seguridad"},
    {"numero": 5, "titulo": "Fallecido y condición", "corto": "Datos e inhumación"},
    {"numero": 6, "titulo": "Soportes en PDF", "corto": "Según condición"},
    {"numero": 7, "titulo": "Resumen del trámite", "corto": "Revisión y envío"},
]

TOTAL_PASOS = len(PASOS)


def staff_required(view):
    return user_passes_test(lambda u: u.is_active and u.is_staff, login_url="funcionario_login")(view)


def funeraria_required(view):
    return user_passes_test(
        lambda u: u.is_active and (u.groups.filter(name="Funeraria").exists() or u.is_superuser),
        login_url="solemnidad:funeraria_login",
    )(view)


def solicitud_borrador(request):
    uid = request.session.get("solemnidad_uuid")
    if not uid:
        return None
    return SolicitudSolemnidad.objects.filter(uuid=uid, estado=SolicitudSolemnidad.Estado.BORRADOR).first()


def tramite(request, paso=1):
    if paso not in range(1, TOTAL_PASOS + 1):
        raise Http404
    solicitud = solicitud_borrador(request)

    if paso > 1 and not solicitud:
        messages.info(request, "Inicia la solicitud de solemnidad para continuar.")
        return redirect("solemnidad:tramite")
    if solicitud and paso > solicitud.paso_maximo:
        return redirect("solemnidad:tramite_paso", solicitud.paso_maximo)

    if request.method == "POST":
        if paso == 1:
            if not solicitud:
                solicitud = SolicitudSolemnidad.objects.create()
                request.session["solemnidad_uuid"] = str(solicitud.uuid)
            solicitud.avanzar(1)
            return redirect("solemnidad:tramite_paso", 2)

        if paso == 2:
            form = IdentidadSolemnidadForm(request.POST, instance=solicitud)
        elif paso == 3:
            form = MetodoSolemnidadForm(request.POST, instance=solicitud)
        elif paso == 4:
            form = VerificacionSolemnidadForm(request.POST)
        elif paso == 5:
            form = FallecidoSolemnidadForm(request.POST, instance=solicitud)
        elif paso == 6:
            form = SoportesSolemnidadForm(request.POST, request.FILES, solicitud=solicitud)
        else:
            form = ResumenSolemnidadForm(request.POST)

        if form.is_valid():
            if paso in (2, 3, 5):
                form.save()
                if paso == 5:
                    solicitud.soportes.exclude(tipo__in=solicitud.soportes_requeridos).delete()
            elif paso == 4:
                solicitud.identidad_verificada = True
                solicitud.save(update_fields=["identidad_verificada", "actualizada_en"])
            elif paso == 6:
                for tipo in solicitud.soportes_requeridos:
                    archivo = form.cleaned_data.get(tipo)
                    if archivo:
                        anterior = SoporteSolemnidad.objects.filter(solicitud=solicitud, tipo=tipo).first()
                        if anterior:
                            anterior.archivo.delete(save=False)
                            anterior.delete()
                        SoporteSolemnidad.objects.create(
                            solicitud=solicitud,
                            tipo=tipo,
                            archivo=archivo,
                            nombre_original=archivo.name,
                        )
                if "guardar" in request.POST:
                    messages.success(request, "Soportes guardados correctamente.")
                    return redirect("solemnidad:tramite_paso", 6)
                if not solicitud.soportes_completos:
                    form.add_error(None, "Carga todos los soportes obligatorios antes de continuar.")
                else:
                    solicitud.avanzar(6)
                    return redirect("solemnidad:tramite_paso", 7)
            elif paso == 7:
                if not solicitud.identidad_verificada or not solicitud.soportes_completos:
                    messages.error(request, "El expediente está incompleto. Revisa los pasos anteriores.")
                    return redirect("solemnidad:tramite_paso", solicitud.paso_maximo)
                solicitud.acepta_tratamiento = form.cleaned_data["acepta_tratamiento"]
                solicitud.declara_veracidad = form.cleaned_data["declara_veracidad"]
                solicitud.save(update_fields=["acepta_tratamiento", "declara_veracidad", "actualizada_en"])
                solicitud.radicar()
                EventoSolemnidad.objects.create(
                    solicitud=solicitud,
                    accion="Solicitud radicada",
                    detalle=f"Condición: {solicitud.get_condicion_solemnidad_display()}",
                )
                request.session.pop("solemnidad_uuid", None)
                return redirect("solemnidad:confirmacion", solicitud.uuid)

            if paso < 6:
                solicitud.avanzar(paso)
                return redirect("solemnidad:tramite_paso", paso + 1)
    else:
        if paso == 2:
            form = IdentidadSolemnidadForm(instance=solicitud)
        elif paso == 3:
            form = MetodoSolemnidadForm(instance=solicitud)
        elif paso == 4:
            form = VerificacionSolemnidadForm()
        elif paso == 5:
            form = FallecidoSolemnidadForm(instance=solicitud)
        elif paso == 6:
            form = SoportesSolemnidadForm(solicitud=solicitud)
        elif paso == 7:
            form = ResumenSolemnidadForm(
                initial={
                    "acepta_tratamiento": solicitud.acepta_tratamiento,
                    "declara_veracidad": solicitud.declara_veracidad,
                }
            )
        else:
            form = None

    soportes = {s.tipo: s for s in solicitud.soportes.all()} if solicitud else {}
    return render(
        request,
        "solemnidad/wizard.html",
        {
            "paso": paso,
            "total_pasos": TOTAL_PASOS,
            "paso_info": PASOS[paso - 1],
            "pasos": PASOS,
            "solicitud": solicitud,
            "form": form,
            "soportes": soportes,
            "progreso": round((paso - 1) / TOTAL_PASOS * 100),
        },
    )


def confirmacion(request, uuid):
    solicitud = get_object_or_404(SolicitudSolemnidad, uuid=uuid)
    if solicitud.estado == SolicitudSolemnidad.Estado.BORRADOR:
        raise Http404
    return render(request, "solemnidad/confirmacion.html", {"solicitud": solicitud})


def _pasos_seguimiento(solicitud):
    est = solicitud.estado
    orden = [
        SolicitudSolemnidad.Estado.RADICADA,
        SolicitudSolemnidad.Estado.EN_REVISION,
        SolicitudSolemnidad.Estado.DOCS_RECHAZADOS,
        SolicitudSolemnidad.Estado.EN_FUNERARIA,
        SolicitudSolemnidad.Estado.PENDIENTE_FIRMA,
        SolicitudSolemnidad.Estado.FIRMADA,
        SolicitudSolemnidad.Estado.FINALIZADA,
    ]
    idx = orden.index(est) if est in orden else -1
    return [
        {"titulo": "1. Solicitud radicada", "detalle": solicitud.radicado, "estado": "done"},
        {
            "titulo": "2. Revisión Alcaldía",
            "detalle": "Documentación rechazada" if est == SolicitudSolemnidad.Estado.DOCS_RECHAZADOS else ("Aprobada" if idx >= 3 else "En revisión"),
            "estado": "error" if est == SolicitudSolemnidad.Estado.DOCS_RECHAZADOS else ("done" if idx >= 3 else "active"),
        },
        {
            "titulo": "3. Revisión y aprobación Funeraria",
            "detalle": f"Acta {solicitud.numero_acta} emitida" if idx >= 4 else ("En revisión de funeraria" if idx == 3 else "Pendiente"),
            "estado": "done" if idx >= 4 else ("active" if idx == 3 else "pending"),
        },
        {
            "titulo": "4. Firma digital del solicitante",
            "detalle": f"Firmada por {solicitud.firma_nombre}" if idx >= 5 else ("Lista para firmar" if idx == 4 else "Pendiente"),
            "estado": "done" if idx >= 5 else ("active" if idx == 4 else "pending"),
        },
        {
            "titulo": "5. Evidencia y cierre del servicio",
            "detalle": "Servicio finalizado con evidencia" if idx >= 6 else "Pendiente evidencia de funeraria",
            "estado": "done" if idx >= 6 else ("active" if idx == 5 else "pending"),
        },
    ]


def consulta(request):
    form = ConsultaSolemnidadForm(request.POST or None)
    solicitud = None
    pasos_seguimiento = []
    if request.method == "POST" and form.is_valid():
        solicitud = (
            SolicitudSolemnidad.objects.exclude(estado=SolicitudSolemnidad.Estado.BORRADOR)
            .filter(
                radicado__iexact=form.cleaned_data["radicado"].strip(),
                solicitante_numero_documento__iexact=form.cleaned_data["documento"].strip(),
            )
            .first()
        )
        if not solicitud:
            form.add_error(None, "No encontramos una solicitud de solemnidad con esos datos.")
    if solicitud:
        pasos_seguimiento = _pasos_seguimiento(solicitud)
    return render(
        request,
        "solemnidad/consulta.html",
        {"form": form, "solicitud": solicitud, "pasos_seguimiento": pasos_seguimiento},
    )


def firmar_acta(request, uuid):
    solicitud = get_object_or_404(SolicitudSolemnidad, uuid=uuid)
    if solicitud.estado not in (
        SolicitudSolemnidad.Estado.PENDIENTE_FIRMA,
        SolicitudSolemnidad.Estado.FIRMADA,
        SolicitudSolemnidad.Estado.FINALIZADA,
    ):
        raise Http404

    form = FirmaDigitalForm(
        request.POST or None,
        initial={"firma_nombre": solicitud.solicitante_nombre},
    )
    if request.method == "POST" and solicitud.estado == SolicitudSolemnidad.Estado.PENDIENTE_FIRMA and form.is_valid():
        solicitud.firma_nombre = form.cleaned_data["firma_nombre"].strip()
        solicitud.firma_data_url = (form.cleaned_data.get("firma_data_url") or "").strip()
        solicitud.firmado_en = timezone.now()
        solicitud.estado = SolicitudSolemnidad.Estado.FIRMADA
        solicitud.save(update_fields=["firma_nombre", "firma_data_url", "firmado_en", "estado", "actualizada_en"])
        EventoSolemnidad.objects.create(
            solicitud=solicitud,
            accion="Acta firmada digitalmente por el solicitante",
            detalle=f"Firmado por {solicitud.firma_nombre}",
        )
        messages.success(request, "Firma digital registrada correctamente. Ya puedes descargar el acta firmada.")
        return redirect("solemnidad:firmar_acta", solicitud.uuid)

    return render(request, "solemnidad/firmar_acta.html", {"solicitud": solicitud, "form": form})


def descargar_acta_ciudadano(request, uuid):
    solicitud = get_object_or_404(SolicitudSolemnidad, uuid=uuid)
    if solicitud.estado not in (
        SolicitudSolemnidad.Estado.PENDIENTE_FIRMA,
        SolicitudSolemnidad.Estado.FIRMADA,
        SolicitudSolemnidad.Estado.FINALIZADA,
    ):
        raise Http404
    return FileResponse(
        generar_acta_solemnidad(solicitud),
        as_attachment=True,
        filename=f"{solicitud.numero_acta or solicitud.radicado}.pdf",
        content_type="application/pdf",
    )


def _crear_inhumacion_dadis_desde_solemnidad(sol):
    if sol.solicitud_dadis:
        return sol.solicitud_dadis
    LicenciaTipo.asegurar_catalogo()
    inhumacion = LicenciaTipo.objects.get(codigo=LicenciaTipo.Codigo.INHUMACION)
    tipos_compatibles = {
        Soporte.Tipo.ACTA,
        Soporte.Tipo.ID_SOLICITANTE,
        Soporte.Tipo.ID_FALLECIDO,
        Soporte.Tipo.RN_VIVO,
        Soporte.Tipo.LICENCIA_TRASLADO,
        Soporte.Tipo.FISCALIA,
    }
    dadis = Solicitud.objects.create(
        solicitante_nombre=sol.solicitante_nombre,
        solicitante_tipo_documento=sol.solicitante_tipo_documento if sol.solicitante_tipo_documento in Solicitud.TipoDocumentoSolicitante.values else "CC",
        solicitante_numero_documento=sol.solicitante_numero_documento,
        celular=sol.celular,
        correo=sol.correo,
        metodo_validacion=sol.metodo_validacion or Solicitud.MetodoValidacion.CORREO,
        identidad_verificada=sol.identidad_verificada,
        fallecido_tipo_documento=sol.fallecido_tipo_documento if sol.fallecido_tipo_documento in Solicitud.TipoDocumentoFallecido.values else "CC",
        fallecido_numero_documento=sol.fallecido_numero_documento,
        fallecido_nombre=sol.fallecido_nombre,
        fallecido_sexo=sol.fallecido_sexo,
        fecha_nacimiento=sol.fecha_nacimiento,
        parentesco=sol.parentesco,
        tipo_fallecimiento=sol.tipo_fallecimiento,
        fecha_defuncion=sol.fecha_defuncion,
        acta_defuncion=sol.acta_defuncion,
        es_trasladado_fuera=sol.es_trasladado_fuera,
        parque_cementerial=sol.parque_cementerial,
        acepta_tratamiento=sol.acepta_tratamiento,
        declara_veracidad=sol.declara_veracidad,
    )
    dadis.licencias.add(inhumacion)
    for sop in sol.soportes.filter(tipo__in=tipos_compatibles):
        with sop.archivo.open("rb") as f:
            contenido = f.read()
        nuevo = Soporte(solicitud=dadis, tipo=sop.tipo, nombre_original=sop.nombre_original)
        nuevo.archivo.save(sop.nombre_original, ContentFile(contenido), save=True)
    dadis.radicar()
    return dadis


# -------------------- PANEL FUNCIONARIO ALCALDÍA --------------------

@staff_required
def funcionario_dashboard(request):
    solicitudes = SolicitudSolemnidad.objects.exclude(estado=SolicitudSolemnidad.Estado.BORRADOR)
    estado = request.GET.get("estado", "")
    condicion = request.GET.get("condicion", "")
    busqueda = request.GET.get("q", "").strip()
    if estado in SolicitudSolemnidad.Estado.values and estado != SolicitudSolemnidad.Estado.BORRADOR:
        solicitudes = solicitudes.filter(estado=estado)
    if condicion in SolicitudSolemnidad.Condicion.values:
        solicitudes = solicitudes.filter(condicion_solemnidad=condicion)
    if busqueda:
        solicitudes = solicitudes.filter(
            Q(radicado__icontains=busqueda)
            | Q(solicitante_nombre__icontains=busqueda)
            | Q(solicitante_numero_documento__icontains=busqueda)
            | Q(fallecido_nombre__icontains=busqueda)
        )
    paginator = Paginator(solicitudes, 12)
    pagina = paginator.get_page(request.GET.get("page"))
    base = SolicitudSolemnidad.objects.exclude(estado=SolicitudSolemnidad.Estado.BORRADOR)
    stats = {
        "total": base.count(),
        "pendientes": base.filter(estado__in=[SolicitudSolemnidad.Estado.RADICADA, SolicitudSolemnidad.Estado.EN_REVISION]).count(),
        "en_funeraria": base.filter(estado__in=[SolicitudSolemnidad.Estado.EN_FUNERARIA, SolicitudSolemnidad.Estado.PENDIENTE_FIRMA, SolicitudSolemnidad.Estado.FIRMADA]).count(),
        "finalizadas": base.filter(estado=SolicitudSolemnidad.Estado.FINALIZADA).count(),
    }
    return render(
        request,
        "solemnidad/funcionario_dashboard.html",
        {
            "pagina": pagina,
            "stats": stats,
            "estados": SolicitudSolemnidad.Estado.choices,
            "condiciones": SolicitudSolemnidad.Condicion.choices,
            "estado": estado,
            "condicion": condicion,
            "busqueda": busqueda,
        },
    )


@staff_required
def funcionario_detalle(request, pk):
    solicitud = get_object_or_404(SolicitudSolemnidad.objects.exclude(estado=SolicitudSolemnidad.Estado.BORRADOR), pk=pk)
    rechazo_form = RechazoSolemnidadForm(initial={"motivo_rechazo": solicitud.motivo_rechazo})

    if request.method == "POST":
        accion = request.POST.get("accion")
        if accion == "soporte":
            soporte = get_object_or_404(SoporteSolemnidad, pk=request.POST.get("soporte_id"), solicitud=solicitud)
            nuevo_estado = request.POST.get("estado_soporte")
            observacion = request.POST.get("observacion", "").strip()[:300]
            if nuevo_estado not in SoporteSolemnidad.Estado.values:
                messages.error(request, "Estado de documento inválido.")
                return redirect("solemnidad:funcionario_detalle", pk)
            if nuevo_estado == SoporteSolemnidad.Estado.RECHAZADO and not observacion:
                messages.error(request, f"Debes indicar el motivo del rechazo para {soporte.get_tipo_display()}.")
                return redirect("solemnidad:funcionario_detalle", pk)
            soporte.estado = nuevo_estado
            soporte.observacion = observacion
            soporte.revisado_en = timezone.now()
            soporte.save(update_fields=["estado", "observacion", "revisado_en"])

            if nuevo_estado == SoporteSolemnidad.Estado.RECHAZADO:
                if solicitud.estado not in (SolicitudSolemnidad.Estado.RECHAZADA, SolicitudSolemnidad.Estado.FINALIZADA):
                    solicitud.estado = SolicitudSolemnidad.Estado.DOCS_RECHAZADOS
                    solicitud.save(update_fields=["estado", "actualizada_en"])
                EventoSolemnidad.objects.create(
                    solicitud=solicitud,
                    actor=request.user,
                    accion="Documento rechazado por Alcaldía",
                    detalle=f"{soporte.get_tipo_display()}: {observacion}",
                )
                messages.warning(request, f"{soporte.get_tipo_display()} rechazado.")
            else:
                if solicitud.estado == SolicitudSolemnidad.Estado.DOCS_RECHAZADOS and not solicitud.tiene_documentos_rechazados:
                    solicitud.estado = SolicitudSolemnidad.Estado.EN_REVISION
                    solicitud.save(update_fields=["estado", "actualizada_en"])
                EventoSolemnidad.objects.create(
                    solicitud=solicitud,
                    actor=request.user,
                    accion="Documento aprobado por Alcaldía",
                    detalle=soporte.get_tipo_display(),
                )
                messages.success(request, f"{soporte.get_tipo_display()} aprobado.")

        elif accion == "revision":
            solicitud.estado = SolicitudSolemnidad.Estado.EN_REVISION
            solicitud.revisada_por = request.user
            solicitud.save(update_fields=["estado", "revisada_por", "actualizada_en"])
            EventoSolemnidad.objects.create(solicitud=solicitud, actor=request.user, accion="Revisión iniciada")
            messages.success(request, "La solicitud quedó en revisión.")

        elif accion == "aprobar":
            if solicitud.tiene_documentos_rechazados or not solicitud.soportes_aprobados:
                messages.error(request, "No se puede remitir a funeraria: todos los documentos deben estar aprobados.")
            else:
                if solicitud.solicita_inhumacion and not solicitud.solicitud_dadis:
                    solicitud.solicitud_dadis = _crear_inhumacion_dadis_desde_solemnidad(solicitud)
                solicitud.estado = SolicitudSolemnidad.Estado.EN_FUNERARIA
                solicitud.revisada_por = request.user
                solicitud.save(update_fields=["solicitud_dadis", "estado", "revisada_por", "actualizada_en"])
                EventoSolemnidad.objects.create(
                    solicitud=solicitud,
                    actor=request.user,
                    accion="Aprobada por Alcaldía · Remitida a funeraria",
                    detalle=f"Licencia DADIS creada: {solicitud.solicitud_dadis.radicado}" if solicitud.solicitud_dadis else "",
                )
                messages.success(request, "Solicitud aprobada y remitida a la funeraria.")

        elif accion == "rechazar":
            rechazo_form = RechazoSolemnidadForm(request.POST)
            if rechazo_form.is_valid():
                solicitud.estado = SolicitudSolemnidad.Estado.RECHAZADA
                solicitud.motivo_rechazo = rechazo_form.cleaned_data["motivo_rechazo"]
                solicitud.revisada_por = request.user
                solicitud.save(update_fields=["estado", "motivo_rechazo", "revisada_por", "actualizada_en"])
                EventoSolemnidad.objects.create(
                    solicitud=solicitud,
                    actor=request.user,
                    accion="Solicitud rechazada por Alcaldía",
                    detalle=solicitud.motivo_rechazo,
                )
                messages.success(request, "La solicitud fue rechazada.")
            else:
                messages.error(request, "Debes indicar el motivo del rechazo.")

        return redirect("solemnidad:funcionario_detalle", pk)

    return render(
        request,
        "solemnidad/funcionario_detalle.html",
        {
            "solicitud": solicitud,
            "soportes": solicitud.soportes.all(),
            "rechazo_form": rechazo_form,
            "eventos": solicitud.eventos.all()[:15],
        },
    )


@staff_required
@require_GET
def ver_soporte(request, pk, soporte_id):
    soporte = get_object_or_404(SoporteSolemnidad, pk=soporte_id, solicitud_id=pk)
    return FileResponse(soporte.archivo.open("rb"), content_type="application/pdf")


# -------------------- PANEL FUNERARIA --------------------

@funeraria_required
def funeraria_dashboard(request):
    estados_funeraria = [
        SolicitudSolemnidad.Estado.EN_FUNERARIA,
        SolicitudSolemnidad.Estado.PENDIENTE_FIRMA,
        SolicitudSolemnidad.Estado.FIRMADA,
        SolicitudSolemnidad.Estado.FINALIZADA,
        SolicitudSolemnidad.Estado.RECHAZADA,
    ]
    solicitudes = SolicitudSolemnidad.objects.filter(estado__in=estados_funeraria)
    estado = request.GET.get("estado", "")
    busqueda = request.GET.get("q", "").strip()
    if estado in estados_funeraria:
        solicitudes = solicitudes.filter(estado=estado)
    if busqueda:
        solicitudes = solicitudes.filter(
            Q(radicado__icontains=busqueda)
            | Q(solicitante_nombre__icontains=busqueda)
            | Q(fallecido_nombre__icontains=busqueda)
        )
    paginator = Paginator(solicitudes, 12)
    pagina = paginator.get_page(request.GET.get("page"))
    stats = {
        "por_atender": SolicitudSolemnidad.objects.filter(estado=SolicitudSolemnidad.Estado.EN_FUNERARIA).count(),
        "pendiente_firma": SolicitudSolemnidad.objects.filter(estado=SolicitudSolemnidad.Estado.PENDIENTE_FIRMA).count(),
        "para_evidencia": SolicitudSolemnidad.objects.filter(estado=SolicitudSolemnidad.Estado.FIRMADA).count(),
        "finalizadas": SolicitudSolemnidad.objects.filter(estado=SolicitudSolemnidad.Estado.FINALIZADA).count(),
    }
    return render(
        request,
        "solemnidad/funeraria_dashboard.html",
        {
            "pagina": pagina,
            "stats": stats,
            "estado": estado,
            "busqueda": busqueda,
            "estados_funeraria": [
                (e, SolicitudSolemnidad.Estado(e).label) for e in estados_funeraria
            ],
        },
    )


@funeraria_required
def funeraria_detalle(request, pk):
    solicitud = get_object_or_404(
        SolicitudSolemnidad.objects.exclude(estado=SolicitudSolemnidad.Estado.BORRADOR),
        pk=pk,
    )
    implementos_form = ImplementosEntregaForm(instance=solicitud)
    rechazo_form = RechazoSolemnidadForm(initial={"motivo_rechazo": solicitud.motivo_rechazo})
    evidencia_form = EvidenciaFunerariaForm()

    if request.method == "POST":
        accion = request.POST.get("accion")
        if accion == "reemplazar_soporte":
            soporte = get_object_or_404(SoporteSolemnidad, pk=request.POST.get("soporte_id"), solicitud=solicitud)
            nuevo_archivo = request.FILES.get("nuevo_archivo")
            if not nuevo_archivo:
                messages.error(request, "Selecciona un archivo PDF para reemplazar el soporte.")
            elif not nuevo_archivo.name.lower().endswith(".pdf") or nuevo_archivo.size > 10 * 1024 * 1024:
                messages.error(request, "El reemplazo debe ser un PDF válido de máximo 10 MB.")
            else:
                if soporte.archivo:
                    soporte.archivo.delete(save=False)
                soporte.archivo = nuevo_archivo
                soporte.nombre_original = nuevo_archivo.name
                soporte.reemplazado_por_funeraria = True
                soporte.estado = SoporteSolemnidad.Estado.APROBADO
                soporte.observacion = "Reemplazado por funeraria como ayuda al usuario."
                soporte.revisado_en = timezone.now()
                soporte.save()
                EventoSolemnidad.objects.create(
                    solicitud=solicitud,
                    actor=request.user,
                    accion="Soporte reemplazado por funeraria",
                    detalle=f"{soporte.get_tipo_display()} ({nuevo_archivo.name})",
                )
                messages.success(request, f"{soporte.get_tipo_display()} reemplazado correctamente.")

        elif accion == "emitir_acta":
            implementos_form = ImplementosEntregaForm(request.POST, instance=solicitud)
            if implementos_form.is_valid():
                implementos_form.save()
                solicitud.funeraria_usuario = request.user
                solicitud.numero_acta = f"SOL-{timezone.localdate().year}-{solicitud.id:06d}"
                solicitud.acta_emitida_en = timezone.now()
                solicitud.estado = SolicitudSolemnidad.Estado.PENDIENTE_FIRMA
                solicitud.save(
                    update_fields=[
                        "funeraria_usuario",
                        "numero_acta",
                        "acta_emitida_en",
                        "estado",
                        "actualizada_en",
                    ]
                )
                EventoSolemnidad.objects.create(
                    solicitud=solicitud,
                    actor=request.user,
                    accion="Servicio aprobado por funeraria · Acta emitida",
                    detalle=f"Acta {solicitud.numero_acta} lista para firma digital del solicitante.",
                )
                messages.success(request, "Servicio aprobado y acta de entrega emitida. El solicitante ya puede firmarla digitalmente.")

        elif accion == "rechazar":
            rechazo_form = RechazoSolemnidadForm(request.POST)
            if rechazo_form.is_valid():
                solicitud.estado = SolicitudSolemnidad.Estado.RECHAZADA
                solicitud.motivo_rechazo = rechazo_form.cleaned_data["motivo_rechazo"]
                solicitud.funeraria_usuario = request.user
                solicitud.save(update_fields=["estado", "motivo_rechazo", "funeraria_usuario", "actualizada_en"])
                EventoSolemnidad.objects.create(
                    solicitud=solicitud,
                    actor=request.user,
                    accion="Solicitud rechazada por funeraria",
                    detalle=solicitud.motivo_rechazo,
                )
                messages.success(request, "La solicitud fue rechazada por irregularidad.")
            else:
                messages.error(request, "Debes indicar el motivo del rechazo.")

        elif accion == "subir_evidencia":
            if solicitud.estado != SolicitudSolemnidad.Estado.FIRMADA:
                messages.error(request, "El solicitante debe firmar el acta antes de finalizar el servicio.")
            else:
                evidencia_form = EvidenciaFunerariaForm(request.POST, request.FILES)
                if evidencia_form.is_valid():
                    solicitud.evidencia_archivo = evidencia_form.cleaned_data["evidencia_archivo"]
                    solicitud.evidencia_observacion = evidencia_form.cleaned_data.get("evidencia_observacion", "").strip()
                    solicitud.finalizada_en = timezone.now()
                    solicitud.estado = SolicitudSolemnidad.Estado.FINALIZADA
                    solicitud.save(
                        update_fields=[
                            "evidencia_archivo",
                            "evidencia_observacion",
                            "finalizada_en",
                            "estado",
                            "actualizada_en",
                        ]
                    )
                    EventoSolemnidad.objects.create(
                        solicitud=solicitud,
                        actor=request.user,
                        accion="Evidencia cargada · Servicio finalizado",
                        detalle=solicitud.evidencia_observacion or solicitud.evidencia_archivo.name,
                    )
                    messages.success(request, "Evidencia registrada y servicio de solemnidad finalizado.")
                else:
                    messages.error(request, "Verifica el archivo de evidencia.")

        return redirect("solemnidad:funeraria_detalle", pk)

    return render(
        request,
        "solemnidad/funeraria_detalle.html",
        {
            "solicitud": solicitud,
            "soportes": solicitud.soportes.all(),
            "implementos_form": implementos_form,
            "rechazo_form": rechazo_form,
            "evidencia_form": evidencia_form,
            "eventos": solicitud.eventos.all()[:15],
        },
    )


@funeraria_required
@require_GET
def ver_soporte_funeraria(request, pk, soporte_id):
    soporte = get_object_or_404(SoporteSolemnidad, pk=soporte_id, solicitud_id=pk)
    return FileResponse(soporte.archivo.open("rb"), content_type="application/pdf")


@funeraria_required
@require_GET
def descargar_acta_funeraria(request, pk):
    solicitud = get_object_or_404(SolicitudSolemnidad, pk=pk)
    if solicitud.estado not in (
        SolicitudSolemnidad.Estado.PENDIENTE_FIRMA,
        SolicitudSolemnidad.Estado.FIRMADA,
        SolicitudSolemnidad.Estado.FINALIZADA,
    ):
        raise Http404
    return FileResponse(
        generar_acta_solemnidad(solicitud),
        as_attachment=True,
        filename=f"{solicitud.numero_acta or solicitud.radicado}.pdf",
        content_type="application/pdf",
    )


@funeraria_required
@require_GET
def ver_evidencia_funeraria(request, pk):
    solicitud = get_object_or_404(SolicitudSolemnidad, pk=pk)
    if not solicitud.evidencia_archivo:
        raise Http404
    return FileResponse(solicitud.evidencia_archivo.open("rb"))
