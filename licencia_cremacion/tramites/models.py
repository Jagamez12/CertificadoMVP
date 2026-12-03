import uuid
from pathlib import Path
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


def validar_pdf(archivo):
    extension = Path(archivo.name).suffix.lower()
    if extension != ".pdf":
        raise ValidationError("El soporte debe ser un archivo PDF.")
    if archivo.size > 10 * 1024 * 1024:
        raise ValidationError("El archivo no puede superar 10 MB.")


def ruta_soporte(instance, filename):
    return f"soportes/{instance.solicitud.uuid}/{instance.tipo}{Path(filename).suffix.lower()}"


class LicenciaTipo(models.Model):
    class Codigo(models.TextChoices):
        INHUMACION = "INHUMACION", "Licencia de inhumación"
        EXHUMACION = "EXHUMACION", "Licencia de exhumación"
        CREMACION = "CREMACION", "Licencia de cremación de restos"
        TRASLADO_RESTOS = "TRASLADO_RESTOS", "Licencia de traslado de restos"
        TRASLADO_CENIZAS = "TRASLADO_CENIZAS", "Licencia de traslado de cenizas"

    codigo = models.CharField(max_length=30, choices=Codigo.choices, unique=True)
    nombre = models.CharField(max_length=120)
    descripcion = models.CharField(max_length=255, blank=True)
    orden = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ["orden", "id"]
        verbose_name = "Tipo de licencia"
        verbose_name_plural = "Tipos de licencia"

    def __str__(self):
        return self.nombre

    @classmethod
    def asegurar_catalogo(cls):
        catalogo = [
            (
                cls.Codigo.INHUMACION,
                "Licencia de inhumación",
                "Autorización para sepultar el cuerpo en un parque cementerial.",
                1,
            ),
            (
                cls.Codigo.EXHUMACION,
                "Licencia de exhumación",
                "Autorización para extraer restos de una bóveda o sepultura (permite combinar con traslado o cremación).",
                2,
            ),
            (
                cls.Codigo.CREMACION,
                "Licencia de cremación de restos",
                "Autorización para cremar restos óseos humanos (permite combinar con traslado de cenizas).",
                3,
            ),
            (
                cls.Codigo.TRASLADO_RESTOS,
                "Licencia de traslado de restos",
                "Autorización para trasladar restos exhumados hacia otro cementerio.",
                4,
            ),
            (
                cls.Codigo.TRASLADO_CENIZAS,
                "Licencia de traslado de cenizas",
                "Autorización para trasladar las cenizas producto de una cremación.",
                5,
            ),
        ]
        for codigo, nombre, descripcion, orden in catalogo:
            cls.objects.update_or_create(
                codigo=codigo,
                defaults={"nombre": nombre, "descripcion": descripcion, "orden": orden},
            )


class Solicitud(models.Model):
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

    class Estado(models.TextChoices):
        BORRADOR = "BORRADOR", "Borrador"
        RADICADA = "RADICADA", "Radicada"
        EN_REVISION = "EN_REVISION", "En revisión"
        OBSERVADA = "OBSERVADA", "Observada"
        RECHAZADA = "RECHAZADA", "Rechazada"
        EXPEDIDA = "EXPEDIDA", "Licencia(s) expedida(s)"

    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    radicado = models.CharField(max_length=24, unique=True, null=True, blank=True)
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.BORRADOR)
    paso_actual = models.PositiveSmallIntegerField(default=1)
    paso_maximo = models.PositiveSmallIntegerField(default=1)

    licencias = models.ManyToManyField(LicenciaTipo, related_name="solicitudes", blank=True)

    solicitante_nombre = models.CharField(max_length=180, blank=True)
    solicitante_tipo_documento = models.CharField(max_length=2, choices=TipoDocumentoSolicitante.choices, blank=True)
    solicitante_numero_documento = models.CharField(max_length=30, blank=True)
    celular = models.CharField(max_length=20, blank=True)
    correo = models.EmailField(blank=True)
    metodo_validacion = models.CharField(max_length=10, choices=MetodoValidacion.choices, blank=False)
    identidad_verificada = models.BooleanField(default=False)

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

    acepta_tratamiento = models.BooleanField(default=False)
    declara_veracidad = models.BooleanField(default=False)
    creada_en = models.DateTimeField(auto_now_add=True)
    actualizada_en = models.DateTimeField(auto_now=True)
    radicada_en = models.DateTimeField(null=True, blank=True)
    observaciones = models.TextField(blank=True)
    revisada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="solicitudes_revisadas",
    )
    expedida_en = models.DateTimeField(null=True, blank=True)
    expedida_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="certificados_expedidos",
    )
    numero_certificado = models.CharField(max_length=30, unique=True, null=True, blank=True)

    class Meta:
        ordering = ["-creada_en"]

    def __str__(self):
        return self.radicado or f"Borrador {self.id}"

    def avanzar(self, paso):
        self.paso_actual = paso + 1
        self.paso_maximo = max(self.paso_maximo, paso + 1)
        self.save(update_fields=["paso_actual", "paso_maximo", "actualizada_en"])

    @property
    def codigos_licencias(self):
        codigos = list(self.licencias.values_list("codigo", flat=True))
        return codigos

    @property
    def nombres_licencias(self):
        nombres = [lic.nombre for lic in self.licencias.all()]
        return ", ".join(nombres) if nombres else "Licencia de cremación de restos"

    @property
    def soportes_requeridos(self):
        codigos = set(self.codigos_licencias)
        if not codigos:
            codigos = {LicenciaTipo.Codigo.CREMACION}

        requeridos = [Soporte.Tipo.ACTA, Soporte.Tipo.ID_SOLICITANTE]

        # Documento de identidad del fallecido es obligatorio en Inhumación (o cuando no hay selección específica en legado)
        if LicenciaTipo.Codigo.INHUMACION in codigos or not self.licencias.exists():
            requeridos.append(Soporte.Tipo.ID_FALLECIDO)

        if self.fallecido_tipo_documento == "RN":
            requeridos.append(Soporte.Tipo.RN_VIVO)

        # Licencia de traslado de cadáver si es trasladado por fuera de Cartagena (Inhumación / general)
        if self.es_trasladado_fuera and (
            LicenciaTipo.Codigo.INHUMACION in codigos or len(codigos) > 0
        ):
            requeridos.append(Soporte.Tipo.LICENCIA_TRASLADO)

        # Documento de conocimiento de Fiscalía si muerte es NO_NATURAL
        licencias_con_fiscalia = {
            LicenciaTipo.Codigo.INHUMACION,
            LicenciaTipo.Codigo.EXHUMACION,
            LicenciaTipo.Codigo.TRASLADO_RESTOS,
            LicenciaTipo.Codigo.CREMACION,
        }
        if self.tipo_fallecimiento == "NO_NATURAL" and (codigos & licencias_con_fiscalia):
            requeridos.append(Soporte.Tipo.FISCALIA)

        # Título de propiedad de elemento sepulcral si Traslado de restos con destino DISTRITAL
        if LicenciaTipo.Codigo.TRASLADO_RESTOS in codigos:
            datos_traslado = getattr(self, "datos_traslado_restos", None)
            if (
                datos_traslado
                and datos_traslado.tipo_cementerio_destino
                == TrasladoRestosDatos.TipoCementerioDestino.DISTRITAL
            ):
                requeridos.append(Soporte.Tipo.TITULO_PROPIEDAD)

        return requeridos

    @property
    def soportes_completos(self):
        cargados = set(self.soportes.values_list("tipo", flat=True))
        return all(tipo in cargados for tipo in self.soportes_requeridos)

    @property
    def soportes_verificados(self):
        verificados = set(self.soportes.filter(verificado=True).values_list("tipo", flat=True))
        return self.soportes_completos and all(tipo in verificados for tipo in self.soportes_requeridos)

    def radicar(self):
        if not self.radicado:
            self.radicado = f"LC-{timezone.localdate().year}-{self.id:06d}"
        self.estado = self.Estado.RADICADA
        self.radicada_en = timezone.now()
        self.save(update_fields=["radicado", "estado", "radicada_en", "actualizada_en"])


class ExhumacionDatos(models.Model):
    solicitud = models.OneToOneField(
        Solicitud, on_delete=models.CASCADE, related_name="datos_exhumacion"
    )
    sector = models.CharField("Sector", max_length=100)
    boveda = models.CharField("Bóveda", max_length=100)
    bloque = models.CharField("Bloque", max_length=100)

    class Meta:
        verbose_name = "Datos de exhumación"
        verbose_name_plural = "Datos de exhumación"

    def __str__(self):
        return f"Exhumación ({self.sector} - {self.boveda} - {self.bloque}) — {self.solicitud}"


class TrasladoRestosDatos(models.Model):
    class TipoCementerioDestino(models.TextChoices):
        DISTRITAL = "DISTRITAL", "Distrital"
        PRIVADO = "PRIVADO", "Privado"
        RURAL = "RURAL", "Rural"

    solicitud = models.OneToOneField(
        Solicitud, on_delete=models.CASCADE, related_name="datos_traslado_restos"
    )
    fecha_inhumacion = models.DateField("Fecha de inhumación")
    cementerio_origen = models.CharField("Cementerio donde están los restos", max_length=180)
    tipo_cementerio_destino = models.CharField(
        "Tipo de cementerio de destino",
        max_length=20,
        choices=TipoCementerioDestino.choices,
    )
    cementerio_destino = models.CharField(
        "Nombre del cementerio al que se dirigen los restos", max_length=180
    )

    class Meta:
        verbose_name = "Datos de traslado de restos"
        verbose_name_plural = "Datos de traslado de restos"

    def __str__(self):
        return f"Traslado de restos ({self.cementerio_origen} -> {self.cementerio_destino}) — {self.solicitud}"


class TrasladoCenizasDatos(models.Model):
    solicitud = models.OneToOneField(
        Solicitud, on_delete=models.CASCADE, related_name="datos_traslado_cenizas"
    )
    cementerio_cremacion = models.CharField(
        "Nombre del cementerio donde se realizó la cremación", max_length=180
    )
    fecha_inhumacion = models.DateField("Fecha de inhumación")

    class Meta:
        verbose_name = "Datos de traslado de cenizas"
        verbose_name_plural = "Datos de traslado de cenizas"

    def __str__(self):
        return f"Traslado de cenizas ({self.cementerio_cremacion}) — {self.solicitud}"


class Soporte(models.Model):
    class Tipo(models.TextChoices):
        ACTA = "ACTA", "Certificado / Acta de defunción del fallecido"
        ID_SOLICITANTE = "ID_SOLICITANTE", "Documento de identidad del solicitante"
        ID_FALLECIDO = "ID_FALLECIDO", "Documento de identidad del fallecido"
        RN_VIVO = "RN_VIVO", "Certificado de recién nacido vivo"
        FISCALIA = "FISCALIA", "Documento de conocimiento de la Fiscalía"
        LICENCIA_TRASLADO = "LICENCIA_TRASLADO", "Licencia de traslado de cadáver"
        TITULO_PROPIEDAD = "TITULO_PROPIEDAD", "Título de propiedad de elemento sepulcral"

    solicitud = models.ForeignKey(Solicitud, on_delete=models.CASCADE, related_name="soportes")
    tipo = models.CharField(max_length=30, choices=Tipo.choices)
    archivo = models.FileField(upload_to=ruta_soporte, validators=[validar_pdf])
    nombre_original = models.CharField(max_length=255)
    verificado = models.BooleanField(default=False)
    observacion = models.CharField(max_length=300, blank=True)
    cargado_en = models.DateTimeField(auto_now_add=True)
    revisado_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["solicitud", "tipo"], name="soporte_unico_por_tipo")]

    def __str__(self):
        return f"{self.get_tipo_display()} — {self.solicitud}"


class EventoRevision(models.Model):
    solicitud = models.ForeignKey(Solicitud, on_delete=models.CASCADE, related_name="eventos")
    funcionario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    accion = models.CharField(max_length=100)
    detalle = models.TextField(blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado_en"]
