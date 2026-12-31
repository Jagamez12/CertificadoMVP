import uuid
from pathlib import Path
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from tramites.models import Solicitud, validar_pdf


def ruta_soporte_solemnidad(instance, filename):
    return f"solemnidad_soportes/{instance.solicitud.uuid}/{instance.tipo}{Path(filename).suffix.lower()}"


def ruta_evidencia_solemnidad(instance, filename):
    return f"solemnidad_evidencias/{instance.uuid}/evidencia{Path(filename).suffix.lower()}"


def validar_evidencia(archivo):
    extension = Path(archivo.name).suffix.lower()
    if extension not in (".pdf", ".jpg", ".jpeg", ".png", ".webp"):
        raise ValidationError("La evidencia debe ser un archivo PDF o imagen (JPG, PNG, WEBP).")
    if archivo.size > 10 * 1024 * 1024:
        raise ValidationError("El archivo no puede superar 10 MB.")


class SolicitudSolemnidad(models.Model):
    class Condicion(models.TextChoices):
        POBREZA_EXTREMA = "POBREZA_EXTREMA", "Residente cartagenero en pobreza extrema"
        HABITANTE_CALLE = "HABITANTE_CALLE", "Habitante de calle"
        ABANDONO = "ABANDONO", "Persona en estado de abandono"
        EXTRANJERO_RESIDENTE = "EXTRANJERO_RESIDENTE", "Extranjero residente (ej. venezolano)"

    class TipoDocumentoSolicitante(models.TextChoices):
        CC = "CC", "Cédula de ciudadanía (CC)"
        TI = "TI", "Tarjeta de identidad (TI)"
        PP = "PP", "Pasaporte (PP)"
        RC = "RC", "Registro civil (RC)"
        CT = "CT", "Cédula de extranjería (CT)"
        PPT = "PT", "Permiso por Protección Temporal (PPT)"

    class TipoDocumentoFallecido(models.TextChoices):
        CC = "CC", "Cédula de ciudadanía (CC)"
        TI = "TI", "Tarjeta de identidad (TI)"
        CT = "CT", "Cédula de extranjería (CT)"
        PP = "PP", "Pasaporte (PP)"
        PPT = "PT", "Permiso por Protección Temporal (PPT)"
        HT = "HT", "Hijo de titular (HT)"
        NP = "NP", "No presenta documento (NP)"
        RN = "RN", "Recién nacido (RN)"

    class SexoFallecido(models.TextChoices):
        MASCULINO = "MASCULINO", "Masculino"
        FEMENINO = "FEMENINO", "Femenino"
        IGNORADO = "IGNORADO", "Ignorado"

    class TipoFallecimiento(models.TextChoices):
        NATURAL = "NATURAL", "Muerte natural"
        NO_NATURAL = "NO_NATURAL", "Muerte no natural"
        ESTUDIO = "ESTUDIO", "En estudio"

    class MetodoValidacion(models.TextChoices):
        CORREO = "CORREO", "Correo electrónico"
        WHATSAPP = "WHATSAPP", "WhatsApp"

    class Estado(models.TextChoices):
        BORRADOR = "BORRADOR", "Borrador"
        RADICADA = "RADICADA", "Radicada"
        EN_REVISION = "EN_REVISION", "En revisión Alcaldía"
        DOCS_RECHAZADOS = "DOCS_RECHAZADOS", "Documentación rechazada"
        EN_FUNERARIA = "EN_FUNERARIA", "Remitida a funeraria"
        PENDIENTE_FIRMA = "PENDIENTE_FIRMA", "Pendiente firma del solicitante"
        FIRMADA = "FIRMADA", "Acta firmada · Pendiente evidencia"
        FINALIZADA = "FINALIZADA", "Servicio finalizado"
        RECHAZADA = "RECHAZADA", "Rechazada"

    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    radicado = models.CharField(max_length=24, unique=True, null=True, blank=True)
    estado = models.CharField(max_length=25, choices=Estado.choices, default=Estado.BORRADOR)
    paso_actual = models.PositiveSmallIntegerField(default=1)
    paso_maximo = models.PositiveSmallIntegerField(default=1)

    # Datos del solicitante / responsable
    solicitante_nombre = models.CharField(max_length=180, blank=True)
    solicitante_tipo_documento = models.CharField(max_length=2, choices=TipoDocumentoSolicitante.choices, blank=True)
    solicitante_numero_documento = models.CharField(max_length=30, blank=True)
    celular = models.CharField(max_length=20, blank=True)
    correo = models.EmailField(blank=True)
    metodo_validacion = models.CharField(max_length=10, choices=MetodoValidacion.choices, blank=False)
    identidad_verificada = models.BooleanField(default=False)

    # Condición de solemnidad y datos del fallecido
    condicion_solemnidad = models.CharField(max_length=25, choices=Condicion.choices, blank=True)
    fallecido_tipo_documento = models.CharField(max_length=2, choices=TipoDocumentoFallecido.choices, blank=True)
    fallecido_numero_documento = models.CharField(max_length=30, blank=True)
    fallecido_nombre = models.CharField(max_length=180, blank=True)
    parentesco = models.CharField(max_length=80, blank=True)
    fecha_defuncion = models.DateField(null=True, blank=True)
    acta_defuncion = models.CharField(max_length=60, blank=True)

    # Solicitud opcional de licencia de inhumación
    solicita_inhumacion = models.BooleanField(default=False)
    fallecido_sexo = models.CharField(max_length=15, choices=SexoFallecido.choices, blank=True)
    fecha_nacimiento = models.DateField(null=True, blank=True)
    tipo_fallecimiento = models.CharField(max_length=20, choices=TipoFallecimiento.choices, blank=True)
    es_trasladado_fuera = models.BooleanField(default=False)
    parque_cementerial = models.CharField(max_length=180, blank=True)

    solicitud_dadis = models.OneToOneField(
        Solicitud,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="solemnidad_relacionada",
    )

    # Gestión Alcaldía y Funeraria
    motivo_rechazo = models.TextField(blank=True)
    revisada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="solemnidades_revisadas",
    )
    funeraria_usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="solemnidades_funeraria",
    )

    # Implementos y acta de entrega
    incluye_ataud = models.BooleanField(default=True)
    incluye_feretro = models.BooleanField(default=True)
    incluye_flores = models.BooleanField(default=True)
    detalle_implementos = models.TextField(
        blank=True,
        default="Ataúd, féretro y arreglo floral de solemnidad (no incluye bóveda ni lote para sepultar).",
    )
    numero_acta = models.CharField(max_length=30, unique=True, null=True, blank=True)
    acta_emitida_en = models.DateTimeField(null=True, blank=True)

    # Firma digital del solicitante
    firma_nombre = models.CharField(max_length=180, blank=True)
    firma_data_url = models.TextField(blank=True)
    firmado_en = models.DateTimeField(null=True, blank=True)

    # Evidencia final de la funeraria
    evidencia_archivo = models.FileField(
        upload_to=ruta_evidencia_solemnidad,
        validators=[validar_evidencia],
        blank=True,
    )
    evidencia_observacion = models.TextField(blank=True)
    finalizada_en = models.DateTimeField(null=True, blank=True)

    acepta_tratamiento = models.BooleanField(default=False)
    declara_veracidad = models.BooleanField(default=False)
    creada_en = models.DateTimeField(auto_now_add=True)
    actualizada_en = models.DateTimeField(auto_now=True)
    radicada_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-creada_en"]
        verbose_name = "Solicitud de solemnidad"
        verbose_name_plural = "Solicitudes de solemnidad"

    def __str__(self):
        return self.radicado or f"Borrador Solemnidad {self.id}"

    def avanzar(self, paso):
        self.paso_actual = paso + 1
        self.paso_maximo = max(self.paso_maximo, paso + 1)
        self.save(update_fields=["paso_actual", "paso_maximo", "actualizada_en"])

    @property
    def soportes_requeridos(self):
        cond = self.condicion_solemnidad
        requeridos = [SoporteSolemnidad.Tipo.ACTA]
        if cond == self.Condicion.POBREZA_EXTREMA:
            requeridos.extend([
                SoporteSolemnidad.Tipo.SISBEN_ADRES,
                SoporteSolemnidad.Tipo.ID_FALLECIDO,
                SoporteSolemnidad.Tipo.ID_SOLICITANTE,
                SoporteSolemnidad.Tipo.RECIBO_SERVICIOS,
            ])
        elif cond == self.Condicion.HABITANTE_CALLE:
            requeridos.extend([
                SoporteSolemnidad.Tipo.SISBEN_ADRES,
                SoporteSolemnidad.Tipo.ID_FALLECIDO,
                SoporteSolemnidad.Tipo.ID_SOLICITANTE,
                SoporteSolemnidad.Tipo.CERT_INDIGENCIA,
            ])
        elif cond == self.Condicion.ABANDONO:
            requeridos.extend([
                SoporteSolemnidad.Tipo.ID_FALLECIDO,
                SoporteSolemnidad.Tipo.ID_SOLICITANTE,
                SoporteSolemnidad.Tipo.RECIBO_SERVICIOS,
            ])
        elif cond == self.Condicion.EXTRANJERO_RESIDENTE:
            requeridos.extend([
                SoporteSolemnidad.Tipo.SISBEN_VECINDAD,
                SoporteSolemnidad.Tipo.ID_FALLECIDO,
                SoporteSolemnidad.Tipo.ID_SOLICITANTE,
                SoporteSolemnidad.Tipo.RECIBO_SERVICIOS,
            ])
        else:
            requeridos.extend([
                SoporteSolemnidad.Tipo.ID_FALLECIDO,
                SoporteSolemnidad.Tipo.ID_SOLICITANTE,
            ])

        if self.solicita_inhumacion:
            if self.fallecido_tipo_documento == "RN":
                requeridos.append(SoporteSolemnidad.Tipo.RN_VIVO)
            if self.es_trasladado_fuera:
                requeridos.append(SoporteSolemnidad.Tipo.LICENCIA_TRASLADO)
            if self.tipo_fallecimiento == "NO_NATURAL":
                requeridos.append(SoporteSolemnidad.Tipo.FISCALIA)
        return requeridos

    @property
    def soportes_completos(self):
        cargados = set(self.soportes.values_list("tipo", flat=True))
        return all(tipo in cargados for tipo in self.soportes_requeridos)

    @property
    def tiene_documentos_rechazados(self):
        return self.soportes.filter(estado=SoporteSolemnidad.Estado.RECHAZADO).exists()

    @property
    def soportes_aprobados(self):
        aprobados = set(
            self.soportes.filter(estado=SoporteSolemnidad.Estado.APROBADO).values_list("tipo", flat=True)
        )
        return (
            self.soportes_completos
            and not self.tiene_documentos_rechazados
            and all(tipo in aprobados for tipo in self.soportes_requeridos)
        )

    def radicar(self):
        if not self.radicado:
            self.radicado = f"SO-{timezone.localdate().year}-{self.id:06d}"
        self.estado = self.Estado.RADICADA
        self.radicada_en = timezone.now()
        self.save(update_fields=["radicado", "estado", "radicada_en", "actualizada_en"])


class SoporteSolemnidad(models.Model):
    class Tipo(models.TextChoices):
        ACTA = "ACTA", "Acta / Certificado de defunción"
        SISBEN_ADRES = "SISBEN_ADRES", "SISBÉN o ADRES del fallecido"
        SISBEN_VECINDAD = "SISBEN_VECINDAD", "SISBÉN o Certificado de vecindad"
        ID_FALLECIDO = "ID_FALLECIDO", "Documento de identidad del fallecido"
        ID_SOLICITANTE = "ID_SOLICITANTE", "Documento de identidad del solicitante / responsable"
        RECIBO_SERVICIOS = "RECIBO_SERVICIOS", "Recibo de servicios públicos"
        CERT_INDIGENCIA = "CERT_INDIGENCIA", "Certificado de indigencia y habitante de calle"
        RN_VIVO = "RN_VIVO", "Certificado de recién nacido vivo"
        LICENCIA_TRASLADO = "LICENCIA_TRASLADO", "Licencia de traslado de cadáver"
        FISCALIA = "FISCALIA", "Documento de conocimiento de la Fiscalía"

    class Estado(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente de revisión"
        APROBADO = "APROBADO", "Aprobado"
        RECHAZADO = "RECHAZADO", "Rechazado"

    solicitud = models.ForeignKey(SolicitudSolemnidad, on_delete=models.CASCADE, related_name="soportes")
    tipo = models.CharField(max_length=30, choices=Tipo.choices)
    archivo = models.FileField(upload_to=ruta_soporte_solemnidad, validators=[validar_pdf])
    nombre_original = models.CharField(max_length=255)
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.PENDIENTE)
    observacion = models.CharField(max_length=300, blank=True)
    reemplazado_por_funeraria = models.BooleanField(default=False)
    cargado_en = models.DateTimeField(auto_now_add=True)
    revisado_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["solicitud", "tipo"], name="solemnidad_soporte_unico_por_tipo")
        ]

    def __str__(self):
        return f"{self.get_tipo_display()} — {self.solicitud}"


class EventoSolemnidad(models.Model):
    solicitud = models.ForeignKey(SolicitudSolemnidad, on_delete=models.CASCADE, related_name="eventos")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    accion = models.CharField(max_length=140)
    detalle = models.TextField(blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado_en"]
