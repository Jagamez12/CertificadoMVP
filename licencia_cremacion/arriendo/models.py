import uuid
from pathlib import Path
from django.conf import settings
from django.db import models
from django.utils import timezone
from tramites.models import Solicitud, validar_pdf


def ruta_soporte_arriendo(instance, filename):
    return f"arriendo_soportes/{instance.solicitud.uuid}/{instance.tipo}{Path(filename).suffix.lower()}"


class SolicitudArriendo(models.Model):
    class TipoDocumentoSolicitante(models.TextChoices):
        CC = "CC", "Cédula de ciudadanía (CC)"
        TI = "TI", "Tarjeta de identidad (TI)"
        PP = "PP", "Pasaporte (PP)"
        RC = "RC", "Registro civil (RC)"
        CT = "CT", "Cédula de extranjería (CT)"

    class TipoDocumentoFallecido(models.TextChoices):
        CC = "CC", "Cédula de ciudadanía (CC)"
        TI = "TI", "Tarjeta de identidad (TI)"
        CT = "CT", "Cédula de extranjería (CT)"
        PP = "PP", "Pasaporte (PP)"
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

    class TipoElemento(models.TextChoices):
        BOVEDA = "BOVEDA", "Bóveda"
        PROFUNDIZACION = "PROFUNDIZACION", "Profundización"

    class Cementerio(models.TextChoices):
        OLAYA = "OLAYA", "Olaya"
        MANGA = "MANGA", "Manga"
        TERNERA = "TERNERA", "Ternera"
        ALBORNOZ = "ALBORNOZ", "Albornoz"

    class Estado(models.TextChoices):
        BORRADOR = "BORRADOR", "Borrador"
        RADICADA = "RADICADA", "Radicada"
        EN_REVISION = "EN_REVISION", "En revisión documental"
        DOCS_RECHAZADOS = "DOCS_RECHAZADOS", "Documentación rechazada"
        PENDIENTE_DADIS = "PENDIENTE_DADIS", "Pendiente licencia DADIS"
        APROBADA_DADIS = "APROBADA_DADIS", "Licencia DADIS aprobada"
        PENDIENTE_PAGO = "PENDIENTE_PAGO", "Pendiente de pago"
        PAGADA = "PAGADA", "Pagada y certificada"
        RECHAZADA = "RECHAZADA", "Rechazada"

    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    radicado = models.CharField(max_length=24, unique=True, null=True, blank=True)
    estado = models.CharField(max_length=25, choices=Estado.choices, default=Estado.BORRADOR)
    paso_actual = models.PositiveSmallIntegerField(default=1)
    paso_maximo = models.PositiveSmallIntegerField(default=1)

    # Datos del solicitante
    solicitante_nombre = models.CharField(max_length=180, blank=True)
    solicitante_tipo_documento = models.CharField(max_length=2, choices=TipoDocumentoSolicitante.choices, blank=True)
    solicitante_numero_documento = models.CharField(max_length=30, blank=True)
    celular = models.CharField(max_length=20, blank=True)
    correo = models.EmailField(blank=True)
    metodo_validacion = models.CharField(max_length=10, choices=MetodoValidacion.choices, blank=False)
    identidad_verificada = models.BooleanField(default=False)

    # Datos del fallecido (flujo de inhumación)
    fallecido_tipo_documento = models.CharField(max_length=2, choices=TipoDocumentoFallecido.choices, blank=True)
    fallecido_numero_documento = models.CharField(max_length=30, blank=True)
    fallecido_nombre = models.CharField(max_length=180, blank=True)
    fallecido_sexo = models.CharField(max_length=15, choices=SexoFallecido.choices, blank=True)
    fecha_nacimiento = models.DateField(null=True, blank=True)
    parentesco = models.CharField(max_length=80, blank=True)
    tipo_fallecimiento = models.CharField(max_length=20, choices=TipoFallecimiento.choices, blank=True)
    fecha_defuncion = models.DateField(null=True, blank=True)
    acta_defuncion = models.CharField(max_length=60, blank=True)
    es_trasladado_fuera = models.BooleanField(default=False)
    parque_cementerial = models.CharField(max_length=180, blank=True)

    # Datos del elemento sepulcral (asignados por el funcionario)
    tipo_elemento = models.CharField(max_length=20, choices=TipoElemento.choices, blank=True)
    cementerio = models.CharField(max_length=20, choices=Cementerio.choices, blank=True)
    sector = models.CharField(max_length=100, blank=True)
    numero_elemento = models.CharField(max_length=60, blank=True)

    # Relación con solicitud de inhumación en DADIS
    solicitud_dadis = models.OneToOneField(
        Solicitud,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="arriendo_relacionado",
    )

    # Gestión, rechazo y pago
    motivo_rechazo = models.TextField(blank=True)
    revisada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="arriendos_revisados",
    )
    enlace_pago_enviado_en = models.DateTimeField(null=True, blank=True)
    pagado_en = models.DateTimeField(null=True, blank=True)
    metodo_pago_simulado = models.CharField(max_length=40, blank=True)
    referencia_pago = models.CharField(max_length=40, blank=True)
    valor_pago = models.PositiveIntegerField(default=450000)
    numero_certificado_pago = models.CharField(max_length=30, unique=True, null=True, blank=True)

    acepta_tratamiento = models.BooleanField(default=False)
    declara_veracidad = models.BooleanField(default=False)
    creada_en = models.DateTimeField(auto_now_add=True)
    actualizada_en = models.DateTimeField(auto_now=True)
    radicada_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-creada_en"]
        verbose_name = "Solicitud de arriendo"
        verbose_name_plural = "Solicitudes de arriendo"

    def __str__(self):
        return self.radicado or f"Borrador Arriendo {self.id}"

    def avanzar(self, paso):
        self.paso_actual = paso + 1
        self.paso_maximo = max(self.paso_maximo, paso + 1)
        self.save(update_fields=["paso_actual", "paso_maximo", "actualizada_en"])

    @property
    def soportes_requeridos(self):
        requeridos = [
            SoporteArriendo.Tipo.ACTA,
            SoporteArriendo.Tipo.ID_SOLICITANTE,
            SoporteArriendo.Tipo.ID_FALLECIDO,
        ]
        if self.fallecido_tipo_documento == "RN":
            requeridos.append(SoporteArriendo.Tipo.RN_VIVO)
        if self.es_trasladado_fuera:
            requeridos.append(SoporteArriendo.Tipo.LICENCIA_TRASLADO)
        if self.tipo_fallecimiento == "NO_NATURAL":
            requeridos.append(SoporteArriendo.Tipo.FISCALIA)
        return requeridos

    @property
    def soportes_completos(self):
        cargados = set(self.soportes.values_list("tipo", flat=True))
        return all(tipo in cargados for tipo in self.soportes_requeridos)

    @property
    def tiene_documentos_rechazados(self):
        return self.soportes.filter(estado=SoporteArriendo.Estado.RECHAZADO).exists()

    @property
    def soportes_aprobados(self):
        aprobados = set(
            self.soportes.filter(estado=SoporteArriendo.Estado.APROBADO).values_list("tipo", flat=True)
        )
        return (
            self.soportes_completos
            and not self.tiene_documentos_rechazados
            and all(tipo in aprobados for tipo in self.soportes_requeridos)
        )

    @property
    def elemento_asignado_completo(self):
        return all([self.tipo_elemento, self.cementerio, self.sector.strip(), self.numero_elemento.strip()])

    @property
    def puede_aprobar(self):
        return self.soportes_aprobados and self.elemento_asignado_completo

    def radicar(self):
        if not self.radicado:
            self.radicado = f"AR-{timezone.localdate().year}-{self.id:06d}"
        self.estado = self.Estado.RADICADA
        self.radicada_en = timezone.now()
        self.save(update_fields=["radicado", "estado", "radicada_en", "actualizada_en"])


class SoporteArriendo(models.Model):
    class Tipo(models.TextChoices):
        ACTA = "ACTA", "Certificado / Acta de defunción del fallecido"
        ID_SOLICITANTE = "ID_SOLICITANTE", "Documento de identidad del solicitante"
        ID_FALLECIDO = "ID_FALLECIDO", "Documento de identidad del fallecido"
        RN_VIVO = "RN_VIVO", "Certificado de recién nacido vivo"
        FISCALIA = "FISCALIA", "Documento de conocimiento de la Fiscalía"
        LICENCIA_TRASLADO = "LICENCIA_TRASLADO", "Licencia de traslado de cadáver"

    class Estado(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente de revisión"
        APROBADO = "APROBADO", "Aprobado"
        RECHAZADO = "RECHAZADO", "Rechazado"

    solicitud = models.ForeignKey(SolicitudArriendo, on_delete=models.CASCADE, related_name="soportes")
    tipo = models.CharField(max_length=30, choices=Tipo.choices)
    archivo = models.FileField(upload_to=ruta_soporte_arriendo, validators=[validar_pdf])
    nombre_original = models.CharField(max_length=255)
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.PENDIENTE)
    observacion = models.CharField(max_length=300, blank=True)
    cargado_en = models.DateTimeField(auto_now_add=True)
    revisado_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["solicitud", "tipo"], name="arriendo_soporte_unico_por_tipo")
        ]

    def __str__(self):
        return f"{self.get_tipo_display()} — {self.solicitud}"


class EventoArriendo(models.Model):
    solicitud = models.ForeignKey(SolicitudArriendo, on_delete=models.CASCADE, related_name="eventos")
    funcionario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    accion = models.CharField(max_length=120)
    detalle = models.TextField(blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado_en"]
