from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.core.files.base import ContentFile
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET

from tramites.models import LicenciaTipo, Solicitud, Soporte
from .certificados import generar_certificado_arriendo
from .forms import (
    ConsultaArriendoForm,
    ElementoSepulcralForm,
    FallecidoArriendoForm,
    IdentidadArriendoForm,
    MetodoArriendoForm,
    PagoSimuladoForm,
    RechazoArriendoForm,
    ResumenArriendoForm,
    SoportesArriendoForm,
    VerificacionArriendoForm,
)
from .models import EventoArriendo, SolicitudArriendo, SoporteArriendo

PASOS = [
    {"numero": 1, "titulo": "Acerca del trámite", "corto": "Información general"},
    {"numero": 2, "titulo": "Datos del solicitante", "corto": "Identificación y contacto"},
    {"numero": 3, "titulo": "Método de validación", "corto": "Canal de contacto"},
    {"numero": 4, "titulo": "Verificación", "corto": "Código de seguridad"},
    {"numero": 5, "titulo": "Datos del fallecido", "corto": "Flujo de inhumación"},
    {"numero": 6, "titulo": "Soportes en PDF", "corto": "Documentos obligatorios"},
    {"numero": 7, "titulo": "Resumen del trámite", "corto": "Revisión y envío"},
]

TOTAL_PASOS = len(PASOS)


def staff_required(view):
    return user_passes_test(lambda u: u.is_active and u.is_staff, login_url="funcionario_login")(view)


def solicitud_borrador(request):
    uid = request.session.get("arriendo_uuid")
    if not uid:
        return None
    return SolicitudArriendo.objects.filter(uuid=uid, estado=SolicitudArriendo.Estado.BORRADOR).first()


def tramite(request, paso=1):
    if paso not in range(1, TOTAL_PASOS + 1):
        raise Http404
    solicitud = solicitud_borrador(request)

    if paso > 1 and not solicitud:
        messages.info(request, "Inicia el trámite de arriendo para continuar.")
        return redirect("arriendo:tramite")
    if solicitud and paso > solicitud.paso_maximo:
        return redirect("arriendo:tramite_paso", solicitud.paso_maximo)

    if request.method == "POST":
        if paso == 1:
            if not solicitud:
                solicitud = SolicitudArriendo.objects.create()
                request.session["arriendo_uuid"] = str(solicitud.uuid)
            solicitud.avanzar(1)
            return redirect("arriendo:tramite_paso", 2)

        if paso == 2:
            form = IdentidadArriendoForm(request.POST, instance=solicitud)
        elif paso == 3:
            form = MetodoArriendoForm(request.POST, instance=solicitud)
        elif paso == 4:
            form = VerificacionArriendoForm(request.POST)
        elif paso == 5:
            form = FallecidoArriendoForm(request.POST, instance=solicitud)
        elif paso == 6:
            form = SoportesArriendoForm(request.POST, request.FILES, solicitud=solicitud)
        else:
            form = ResumenArriendoForm(request.POST)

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
                        anterior = SoporteArriendo.objects.filter(solicitud=solicitud, tipo=tipo).first()
                        if anterior:
                            anterior.archivo.delete(save=False)
                            anterior.delete()
                        SoporteArriendo.objects.create(
                            solicitud=solicitud,
                            tipo=tipo,
                            archivo=archivo,
                            nombre_original=archivo.name,
                        )
                if "guardar" in request.POST:
                    messages.success(request, "Soportes guardados correctamente.")
                    return redirect("arriendo:tramite_paso", 6)
                if not solicitud.soportes_completos:
                    form.add_error(None, "Carga todos los soportes obligatorios antes de continuar.")
                else:
                    solicitud.avanzar(6)
                    return redirect("arriendo:tramite_paso", 7)
            elif paso == 7:
                if not solicitud.identidad_verificada or not solicitud.soportes_completos:
                    messages.error(request, "El expediente está incompleto. Revisa los pasos anteriores.")
                    return redirect("arriendo:tramite_paso", solicitud.paso_maximo)
                solicitud.acepta_tratamiento = form.cleaned_data["acepta_tratamiento"]
                solicitud.declara_veracidad = form.cleaned_data["declara_veracidad"]
                solicitud.save(update_fields=["acepta_tratamiento", "declara_veracidad", "actualizada_en"])
                solicitud.radicar()
                EventoArriendo.objects.create(
                    solicitud=solicitud,
                    accion="Solicitud radicada",
                    detalle=f"Radicado {solicitud.radicado}",
                )
                request.session.pop("arriendo_uuid", None)
                return redirect("arriendo:confirmacion", solicitud.uuid)

            if paso < 6:
                solicitud.avanzar(paso)
                return redirect("arriendo:tramite_paso", paso + 1)
    else:
        if paso == 2:
            form = IdentidadArriendoForm(instance=solicitud)
        elif paso == 3:
            form = MetodoArriendoForm(instance=solicitud)
        elif paso == 4:
            form = VerificacionArriendoForm()
        elif paso == 5:
            form = FallecidoArriendoForm(instance=solicitud)
        elif paso == 6:
            form = SoportesArriendoForm(solicitud=solicitud)
        elif paso == 7:
            form = ResumenArriendoForm(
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
        "arriendo/wizard.html",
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
    solicitud = get_object_or_404(SolicitudArriendo, uuid=uuid)
    if solicitud.estado == SolicitudArriendo.Estado.BORRADOR:
        raise Http404
    return render(request, "arriendo/confirmacion.html", {"solicitud": solicitud})


def _construir_pasos_seguimiento(solicitud):
    est = solicitud.estado
    orden = [
        SolicitudArriendo.Estado.RADICADA,
        SolicitudArriendo.Estado.EN_REVISION,
        SolicitudArriendo.Estado.DOCS_RECHAZADOS,
        SolicitudArriendo.Estado.PENDIENTE_DADIS,
        SolicitudArriendo.Estado.APROBADA_DADIS,
        SolicitudArriendo.Estado.PENDIENTE_PAGO,
        SolicitudArriendo.Estado.PAGADA,
    ]
    idx = orden.index(est) if est in orden else -1
    return [
        {
            "titulo": "1. Solicitud radicada",
            "detalle": f"Radicado {solicitud.radicado}",
            "estado": "done",
        },
        {
            "titulo": "2. Revisión documental y asignación",
            "detalle": (
                "Documentación rechazada"
                if est == SolicitudArriendo.Estado.DOCS_RECHAZADOS
                else ("Aprobada y elemento asignado" if idx >= 3 else "En espera de revisión")
            ),
            "estado": "error" if est == SolicitudArriendo.Estado.DOCS_RECHAZADOS else ("done" if idx >= 3 else "active"),
        },
        {
            "titulo": "3. Licencia de inhumación DADIS",
            "detalle": (
                f"Licencia expedida ({solicitud.solicitud_dadis.numero_certificado})"
                if solicitud.solicitud_dadis and solicitud.solicitud_dadis.estado == Solicitud.Estado.EXPEDIDA
                else ("Pendiente aprobación DADIS" if est == SolicitudArriendo.Estado.PENDIENTE_DADIS else "Pendiente")
            ),
            "estado": "done" if idx >= 4 else ("active" if est == SolicitudArriendo.Estado.PENDIENTE_DADIS else "pending"),
        },
        {
            "titulo": "4. Enlace de pago y simulación",
            "detalle": (
                f"Pagado ({solicitud.referencia_pago})"
                if est == SolicitudArriendo.Estado.PAGADA
                else ("Enlace de pago disponible" if est == SolicitudArriendo.Estado.PENDIENTE_PAGO else "Pendiente de envío")
            ),
            "estado": "done" if est == SolicitudArriendo.Estado.PAGADA else ("active" if est == SolicitudArriendo.Estado.PENDIENTE_PAGO else "pending"),
        },
        {
            "titulo": "5. Certificado de pago y arriendo",
            "detalle": (
                solicitud.numero_certificado_pago
                if est == SolicitudArriendo.Estado.PAGADA
                else "Se genera automáticamente tras el pago"
            ),
            "estado": "done" if est == SolicitudArriendo.Estado.PAGADA else "pending",
        },
    ]


def consulta(request):
    form = ConsultaArriendoForm(request.POST or None)
    solicitud = None
    pasos_seguimiento = []
    if request.method == "POST" and form.is_valid():
        solicitud = (
            SolicitudArriendo.objects.exclude(estado=SolicitudArriendo.Estado.BORRADOR)
            .filter(
                radicado__iexact=form.cleaned_data["radicado"].strip(),
                solicitante_numero_documento__iexact=form.cleaned_data["documento"].strip(),
            )
            .first()
        )
        if solicitud:
            request.session["arriendo_consulta_uuid"] = str(solicitud.uuid)
        else:
            request.session.pop("arriendo_consulta_uuid", None)
            form.add_error(None, "No encontramos una solicitud de arriendo con esos datos.")
    elif request.GET.get("radicado") and request.session.get("arriendo_consulta_uuid"):
        solicitud = SolicitudArriendo.objects.filter(
            uuid=request.session.get("arriendo_consulta_uuid"),
            radicado__iexact=request.GET.get("radicado"),
        ).first()

    if solicitud:
        pasos_seguimiento = _construir_pasos_seguimiento(solicitud)

    return render(
        request,
        "arriendo/consulta.html",
        {
            "form": form,
            "solicitud": solicitud,
            "pasos_seguimiento": pasos_seguimiento,
        },
    )


def pago_simulado(request, uuid):
    solicitud = get_object_or_404(SolicitudArriendo, uuid=uuid)
    if solicitud.estado not in (
        SolicitudArriendo.Estado.PENDIENTE_PAGO,
        SolicitudArriendo.Estado.PAGADA,
    ):
        raise Http404

    form = PagoSimuladoForm(request.POST or None)
    if request.method == "POST" and solicitud.estado == SolicitudArriendo.Estado.PENDIENTE_PAGO and form.is_valid():
        solicitud.estado = SolicitudArriendo.Estado.PAGADA
        solicitud.pagado_en = timezone.now()
        solicitud.metodo_pago_simulado = dict(PagoSimuladoForm.METODOS).get(
            form.cleaned_data["metodo_pago"], form.cleaned_data["metodo_pago"]
        )
        solicitud.referencia_pago = f"PAG-{timezone.localdate().year}-{solicitud.id:06d}"
        solicitud.numero_certificado_pago = f"CAR-{timezone.localdate().year}-{solicitud.id:06d}"
        solicitud.save(
            update_fields=[
                "estado",
                "pagado_en",
                "metodo_pago_simulado",
                "referencia_pago",
                "numero_certificado_pago",
                "actualizada_en",
            ]
        )
        EventoArriendo.objects.create(
            solicitud=solicitud,
            accion="Pago simulado confirmado",
            detalle=f"Referencia {solicitud.referencia_pago} · Certificado {solicitud.numero_certificado_pago}",
        )
        messages.success(request, "Pago simulado registrado exitosamente. Ya puedes descargar tu certificado de arriendo.")
        return redirect("arriendo:pago_simulado", solicitud.uuid)

    return render(request, "arriendo/pago_simulado.html", {"solicitud": solicitud, "form": form})


def certificado_ciudadano(request, uuid):
    solicitud = get_object_or_404(SolicitudArriendo, uuid=uuid, estado=SolicitudArriendo.Estado.PAGADA)
    return FileResponse(
        generar_certificado_arriendo(solicitud),
        as_attachment=True,
        filename=f"{solicitud.numero_certificado_pago}.pdf",
        content_type="application/pdf",
    )


def _crear_solicitud_inhumacion_dadis(arriendo):
    LicenciaTipo.asegurar_catalogo()
    inhumacion = LicenciaTipo.objects.get(codigo=LicenciaTipo.Codigo.INHUMACION)
    if arriendo.solicitud_dadis:
        return arriendo.solicitud_dadis

    solicitud_dadis = Solicitud.objects.create(
        solicitante_nombre=arriendo.solicitante_nombre,
        solicitante_tipo_documento=arriendo.solicitante_tipo_documento,
        solicitante_numero_documento=arriendo.solicitante_numero_documento,
        celular=arriendo.celular,
        correo=arriendo.correo,
        metodo_validacion=arriendo.metodo_validacion or Solicitud.MetodoValidacion.CORREO,
        identidad_verificada=arriendo.identidad_verificada,
        fallecido_tipo_documento=arriendo.fallecido_tipo_documento,
        fallecido_numero_documento=arriendo.fallecido_numero_documento,
        fallecido_nombre=arriendo.fallecido_nombre,
        fallecido_sexo=arriendo.fallecido_sexo,
        fecha_nacimiento=arriendo.fecha_nacimiento,
        parentesco=arriendo.parentesco,
        tipo_fallecimiento=arriendo.tipo_fallecimiento,
        fecha_defuncion=arriendo.fecha_defuncion,
        acta_defuncion=arriendo.acta_defuncion,
        es_trasladado_fuera=arriendo.es_trasladado_fuera,
        parque_cementerial=arriendo.get_cementerio_display() or arriendo.parque_cementerial,
        acepta_tratamiento=arriendo.acepta_tratamiento,
        declara_veracidad=arriendo.declara_veracidad,
    )
    solicitud_dadis.licencias.add(inhumacion)
    for sop in arriendo.soportes.all():
        with sop.archivo.open("rb") as f:
            contenido = f.read()
        nuevo_sop = Soporte(
            solicitud=solicitud_dadis,
            tipo=sop.tipo,
            nombre_original=sop.nombre_original,
        )
        nuevo_sop.archivo.save(sop.nombre_original, ContentFile(contenido), save=True)
    solicitud_dadis.radicar()
    return solicitud_dadis


@staff_required
def funcionario_dashboard(request):
    solicitudes = SolicitudArriendo.objects.exclude(estado=SolicitudArriendo.Estado.BORRADOR).select_related("solicitud_dadis")
    estado = request.GET.get("estado", "")
    cementerio = request.GET.get("cementerio", "")
    busqueda = request.GET.get("q", "").strip()
    if estado in SolicitudArriendo.Estado.values and estado != SolicitudArriendo.Estado.BORRADOR:
        solicitudes = solicitudes.filter(estado=estado)
    if cementerio in SolicitudArriendo.Cementerio.values:
        solicitudes = solicitudes.filter(cementerio=cementerio)
    if busqueda:
        solicitudes = solicitudes.filter(
            Q(radicado__icontains=busqueda)
            | Q(solicitante_nombre__icontains=busqueda)
            | Q(solicitante_numero_documento__icontains=busqueda)
            | Q(fallecido_nombre__icontains=busqueda)
        )
    paginator = Paginator(solicitudes, 12)
    pagina = paginator.get_page(request.GET.get("page"))
    base = SolicitudArriendo.objects.exclude(estado=SolicitudArriendo.Estado.BORRADOR)
    stats = {
        "total": base.count(),
        "pendientes": base.filter(estado__in=[SolicitudArriendo.Estado.RADICADA, SolicitudArriendo.Estado.EN_REVISION]).count(),
        "pendiente_dadis": base.filter(estado=SolicitudArriendo.Estado.PENDIENTE_DADIS).count(),
        "pagadas": base.filter(estado=SolicitudArriendo.Estado.PAGADA).count(),
    }
    return render(
        request,
        "arriendo/funcionario_dashboard.html",
        {
            "pagina": pagina,
            "stats": stats,
            "estados": SolicitudArriendo.Estado.choices,
            "cementerios": SolicitudArriendo.Cementerio.choices,
            "estado": estado,
            "cementerio": cementerio,
            "busqueda": busqueda,
        },
    )


@staff_required
def funcionario_detalle(request, pk):
    solicitud = get_object_or_404(SolicitudArriendo.objects.exclude(estado=SolicitudArriendo.Estado.BORRADOR), pk=pk)
    elemento_form = ElementoSepulcralForm(instance=solicitud)
    rechazo_form = RechazoArriendoForm(initial={"motivo_rechazo": solicitud.motivo_rechazo})

    if request.method == "POST":
        accion = request.POST.get("accion")
        if accion == "soporte":
            soporte = get_object_or_404(SoporteArriendo, pk=request.POST.get("soporte_id"), solicitud=solicitud)
            nuevo_estado = request.POST.get("estado_soporte")
            observacion = request.POST.get("observacion", "").strip()[:300]
            if nuevo_estado not in SoporteArriendo.Estado.values:
                messages.error(request, "Estado de documento inválido.")
                return redirect("arriendo:funcionario_detalle", pk)
            if nuevo_estado == SoporteArriendo.Estado.RECHAZADO and not observacion:
                messages.error(request, f"Debes indicar el motivo del rechazo para {soporte.get_tipo_display()}.")
                return redirect("arriendo:funcionario_detalle", pk)
            soporte.estado = nuevo_estado
            soporte.observacion = observacion
            soporte.revisado_en = timezone.now()
            soporte.save(update_fields=["estado", "observacion", "revisado_en"])

            if nuevo_estado == SoporteArriendo.Estado.RECHAZADO:
                if solicitud.estado not in (SolicitudArriendo.Estado.RECHAZADA, SolicitudArriendo.Estado.PAGADA):
                    solicitud.estado = SolicitudArriendo.Estado.DOCS_RECHAZADOS
                    solicitud.save(update_fields=["estado", "actualizada_en"])
                EventoArriendo.objects.create(
                    solicitud=solicitud,
                    funcionario=request.user,
                    accion="Documento rechazado",
                    detalle=f"{soporte.get_tipo_display()}: {observacion}",
                )
                messages.warning(request, f"{soporte.get_tipo_display()} rechazado. La solicitud no podrá aprobarse mientras exista documentación rechazada.")
            else:
                if solicitud.estado == SolicitudArriendo.Estado.DOCS_RECHAZADOS and not solicitud.tiene_documentos_rechazados:
                    solicitud.estado = SolicitudArriendo.Estado.EN_REVISION
                    solicitud.save(update_fields=["estado", "actualizada_en"])
                EventoArriendo.objects.create(
                    solicitud=solicitud,
                    funcionario=request.user,
                    accion="Documento aprobado",
                    detalle=soporte.get_tipo_display(),
                )
                messages.success(request, f"{soporte.get_tipo_display()} aprobado.")

        elif accion == "revision":
            solicitud.estado = SolicitudArriendo.Estado.EN_REVISION
            solicitud.revisada_por = request.user
            solicitud.save(update_fields=["estado", "revisada_por", "actualizada_en"])
            EventoArriendo.objects.create(solicitud=solicitud, funcionario=request.user, accion="Revisión iniciada")
            messages.success(request, "La solicitud quedó en revisión.")

        elif accion == "elemento":
            elemento_form = ElementoSepulcralForm(request.POST, instance=solicitud)
            if elemento_form.is_valid():
                elemento_form.save()
                EventoArriendo.objects.create(
                    solicitud=solicitud,
                    funcionario=request.user,
                    accion="Elemento sepulcral asignado",
                    detalle=f"{solicitud.get_tipo_elemento_display()} · {solicitud.get_cementerio_display()} · Sector {solicitud.sector} · N.° {solicitud.numero_elemento}",
                )
                messages.success(request, "Información del elemento sepulcral guardada.")
            else:
                messages.error(request, "Completa todos los campos del elemento sepulcral.")

        elif accion == "aprobar":
            if solicitud.tiene_documentos_rechazados:
                messages.error(request, "No se puede aprobar la solicitud porque existe documentación rechazada.")
            elif not solicitud.soportes_aprobados:
                messages.error(request, "Debes aprobar todos los documentos obligatorios antes de aprobar la solicitud.")
            elif not solicitud.elemento_asignado_completo:
                messages.error(request, "Debes guardar la información del elemento sepulcral (tipo, cementerio, sector y número) antes de aprobar.")
            else:
                solicitud_dadis = _crear_solicitud_inhumacion_dadis(solicitud)
                solicitud.solicitud_dadis = solicitud_dadis
                solicitud.estado = SolicitudArriendo.Estado.PENDIENTE_DADIS
                solicitud.revisada_por = request.user
                solicitud.save(update_fields=["solicitud_dadis", "estado", "revisada_por", "actualizada_en"])
                EventoArriendo.objects.create(
                    solicitud=solicitud,
                    funcionario=request.user,
                    accion="Solicitud de arriendo aprobada · Enviada a DADIS",
                    detalle=f"Se generó la solicitud de inhumación DADIS {solicitud_dadis.radicado}.",
                )
                messages.success(
                    request,
                    f"Solicitud aprobada. Se creó la solicitud de inhumación DADIS ({solicitud_dadis.radicado}) y quedó pendiente de aprobación por el módulo DADIS.",
                )

        elif accion == "rechazar":
            rechazo_form = RechazoArriendoForm(request.POST)
            if rechazo_form.is_valid():
                solicitud.estado = SolicitudArriendo.Estado.RECHAZADA
                solicitud.motivo_rechazo = rechazo_form.cleaned_data["motivo_rechazo"]
                solicitud.revisada_por = request.user
                solicitud.save(update_fields=["estado", "motivo_rechazo", "revisada_por", "actualizada_en"])
                EventoArriendo.objects.create(
                    solicitud=solicitud,
                    funcionario=request.user,
                    accion="Solicitud de arriendo rechazada",
                    detalle=solicitud.motivo_rechazo,
                )
                messages.success(request, "La solicitud fue rechazada y el motivo quedó visible para el ciudadano.")
            else:
                messages.error(request, "Debes indicar el motivo del rechazo.")

        elif accion == "enviar_pago":
            if solicitud.estado != SolicitudArriendo.Estado.APROBADA_DADIS:
                messages.error(request, "Solo puedes enviar el enlace de pago cuando la licencia de inhumación haya sido aprobada por el DADIS.")
            else:
                solicitud.estado = SolicitudArriendo.Estado.PENDIENTE_PAGO
                solicitud.enlace_pago_enviado_en = timezone.now()
                solicitud.save(update_fields=["estado", "enlace_pago_enviado_en", "actualizada_en"])
                enlace = request.build_absolute_uri(reverse("arriendo:pago_simulado", args=[solicitud.uuid]))
                EventoArriendo.objects.create(
                    solicitud=solicitud,
                    funcionario=request.user,
                    accion="Enlace de pago enviado por correo (Simulado)",
                    detalle=f"Enviado a {solicitud.correo} · Enlace: {enlace}",
                )
                messages.success(request, f"Enlace de pago enviado a {solicitud.correo} y habilitado en la consulta del ciudadano.")

        return redirect("arriendo:funcionario_detalle", pk)

    return render(
        request,
        "arriendo/funcionario_detalle.html",
        {
            "solicitud": solicitud,
            "soportes": solicitud.soportes.all(),
            "elemento_form": elemento_form,
            "rechazo_form": rechazo_form,
            "eventos": solicitud.eventos.all()[:15],
        },
    )


@staff_required
@require_GET
def ver_soporte(request, pk, soporte_id):
    soporte = get_object_or_404(SoporteArriendo, pk=soporte_id, solicitud_id=pk)
    return FileResponse(soporte.archivo.open("rb"), content_type="application/pdf")


@staff_required
@require_GET
def certificado_funcionario(request, pk):
    solicitud = get_object_or_404(SolicitudArriendo, pk=pk, estado=SolicitudArriendo.Estado.PAGADA)
    return FileResponse(
        generar_certificado_arriendo(solicitud),
        as_attachment=True,
        filename=f"{solicitud.numero_certificado_pago}.pdf",
        content_type="application/pdf",
    )
