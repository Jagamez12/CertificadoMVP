import re
from django import forms
from django.utils import timezone
from .models import (
    ExhumacionDatos,
    LicenciaTipo,
    Solicitud,
    Soporte,
    TrasladoCenizasDatos,
    TrasladoRestosDatos,
)


class FormularioBase(forms.Form):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, (forms.CheckboxInput, forms.RadioSelect, forms.CheckboxSelectMultiple)):
                continue
            field.widget.attrs.setdefault("class", "control")
            field.widget.attrs.setdefault("autocomplete", "off")


class ModeloBase(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, (forms.CheckboxInput, forms.RadioSelect, forms.CheckboxSelectMultiple)):
                continue
            field.widget.attrs.setdefault("class", "control")


class IdentidadForm(ModeloBase):
    class Meta:
        model = Solicitud
        fields = [
            "solicitante_nombre",
            "solicitante_tipo_documento",
            "solicitante_numero_documento",
            "celular",
            "correo",
        ]
        labels = {
            "solicitante_nombre": "Nombre y apellido del solicitante",
            "solicitante_tipo_documento": "Tipo de documento",
            "solicitante_numero_documento": "Número de documento",
            "celular": "Número telefónico",
            "correo": "Correo electrónico",
        }
        widgets = {
            "solicitante_nombre": forms.TextInput(attrs={"placeholder": "Como aparece en el documento", "autocomplete": "name"}),
            "solicitante_numero_documento": forms.TextInput(attrs={"placeholder": "Sin puntos ni espacios"}),
            "celular": forms.TextInput(attrs={"placeholder": "Ej. 300 123 4567", "inputmode": "tel", "autocomplete": "tel"}),
            "correo": forms.EmailInput(attrs={"placeholder": "nombre@correo.com", "autocomplete": "email"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.required = True

    def clean_solicitante_numero_documento(self):
        valor = self.cleaned_data["solicitante_numero_documento"].strip()
        if not re.fullmatch(r"[A-Za-z0-9-]{4,30}", valor):
            raise forms.ValidationError("Ingresa un número de documento válido.")
        return valor

    def clean_celular(self):
        valor = self.cleaned_data["celular"].strip()
        if len(re.sub(r"\D", "", valor)) < 7:
            raise forms.ValidationError("Ingresa un número telefónico válido.")
        return valor


class MetodoForm(ModeloBase):
    class Meta:
        model = Solicitud
        fields = ["metodo_validacion"]
        labels = {"metodo_validacion": "¿Dónde quieres recibir el código?"}
        widgets = {"metodo_validacion": forms.RadioSelect}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["metodo_validacion"].required = True
        self.fields["metodo_validacion"].choices = Solicitud.MetodoValidacion.choices


class VerificacionForm(FormularioBase):
    codigo = forms.CharField(
        label="Código de verificación",
        max_length=6,
        min_length=6,
        widget=forms.TextInput(attrs={"inputmode": "numeric", "pattern": "[0-9]{6}", "placeholder": "••••••", "class": "control code-input", "autocomplete": "one-time-code"}),
        help_text="Ingresa los 6 dígitos del código.",
    )

    def clean_codigo(self):
        codigo = self.cleaned_data["codigo"]
        if codigo != "112233":
            raise forms.ValidationError("El código no es correcto. Para esta demo utiliza 112233.")
        return codigo


class FallecidoForm(ModeloBase):
    es_trasladado_fuera = forms.TypedChoiceField(
        label="¿Es trasladado por fuera de Cartagena?",
        choices=[("False", "No"), ("True", "Sí")],
        coerce=lambda x: str(x) == "True",
        widget=forms.Select(attrs={"class": "control"}),
        required=False,
    )

    class Meta:
        model = Solicitud
        fields = [
            "fallecido_nombre",
            "fallecido_tipo_documento",
            "fallecido_numero_documento",
            "fallecido_sexo",
            "fecha_nacimiento",
            "fecha_defuncion",
            "tipo_fallecimiento",
            "parentesco",
            "es_trasladado_fuera",
            "parque_cementerial",
            "acta_defuncion",
        ]
        labels = {
            "fallecido_nombre": "Nombre y apellido del fallecido",
            "fallecido_tipo_documento": "Tipo de documento del fallecido",
            "fallecido_numero_documento": "Número de documento",
            "fallecido_sexo": "Sexo",
            "fecha_nacimiento": "Fecha de nacimiento",
            "fecha_defuncion": "Fecha de fallecimiento",
            "tipo_fallecimiento": "Tipo de muerte",
            "parentesco": "Parentesco del solicitante",
            "parque_cementerial": "Parque cementerial donde será sepultado (si aplica)",
            "acta_defuncion": "Número de certificado / acta de defunción",
        }
        widgets = {
            "fallecido_nombre": forms.TextInput(attrs={"placeholder": "Nombres y apellidos completos"}),
            "parentesco": forms.TextInput(attrs={"placeholder": "Ej. Madre, padre, hijo(a), cónyuge"}),
            "fecha_nacimiento": forms.DateInput(attrs={"type": "date", "max": timezone.localdate().isoformat()}),
            "fecha_defuncion": forms.DateInput(attrs={"type": "date", "max": timezone.localdate().isoformat()}),
            "parque_cementerial": forms.TextInput(attrs={"placeholder": "Nombre del parque cementerial o cementerio"}),
            "acta_defuncion": forms.TextInput(attrs={"placeholder": "Número registrado en el certificado de defunción"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.initial["es_trasladado_fuera"] = "True" if self.instance.es_trasladado_fuera else "False"
        else:
            self.initial["es_trasladado_fuera"] = "False"
        obligatorios = [
            "fallecido_nombre",
            "fallecido_tipo_documento",
            "fallecido_numero_documento",
            "parentesco",
            "tipo_fallecimiento",
            "fecha_defuncion",
        ]
        for campo in obligatorios:
            self.fields[campo].required = True

    def clean_fecha_defuncion(self):
        fecha = self.cleaned_data.get("fecha_defuncion")
        if fecha and fecha > timezone.localdate():
            raise forms.ValidationError("La fecha de fallecimiento no puede estar en el futuro.")
        return fecha

    def clean(self):
        datos = super().clean()
        fnac = datos.get("fecha_nacimiento")
        fdef = datos.get("fecha_defuncion")
        if fnac and fnac > timezone.localdate():
            self.add_error("fecha_nacimiento", "La fecha de nacimiento no puede estar en el futuro.")
        if fnac and fdef and fnac > fdef:
            self.add_error("fecha_nacimiento", "La fecha de nacimiento no puede ser posterior a la fecha de fallecimiento.")
        if datos.get("es_trasladado_fuera") in ("", None):
            datos["es_trasladado_fuera"] = False
        return datos


class LicenciasDetallesForm(FormularioBase):
    licencias = forms.MultipleChoiceField(
        label="Selecciona la(s) licencia(s) que necesitas solicitar",
        choices=LicenciaTipo.Codigo.choices,
        widget=forms.CheckboxSelectMultiple,
        required=True,
        error_messages={"required": "Selecciona al menos una licencia para continuar."},
    )
    # Inhumación (confirmación / edición de parque cementerial si no se llenó antes)
    inhumacion_parque_cementerial = forms.CharField(
        label="Parque cementerial donde será sepultado",
        max_length=180,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Ej. Cementerio Jardines de Cartagena"}),
    )
    # 1. Exhumación: sector, bóveda, bloque
    exhumacion_sector = forms.CharField(
        label="Sector",
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Ej. Sector Norte / San Pedro"}),
    )
    exhumacion_boveda = forms.CharField(
        label="Bóveda",
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Número o código de bóveda"}),
    )
    exhumacion_bloque = forms.CharField(
        label="Bloque",
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Bloque o galería"}),
    )
    # 2. Traslado de restos
    traslado_restos_fecha_inhumacion = forms.DateField(
        label="Fecha de inhumación",
        required=False,
        widget=forms.DateInput(attrs={"type": "date", "max": timezone.localdate().isoformat()}),
    )
    traslado_restos_cementerio_origen = forms.CharField(
        label="Cementerio donde están los restos",
        max_length=180,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Cementerio de origen"}),
    )
    traslado_restos_tipo_destino = forms.ChoiceField(
        label="Tipo de cementerio de destino",
        choices=[("", "Selecciona una opción")] + list(TrasladoRestosDatos.TipoCementerioDestino.choices),
        required=False,
    )
    traslado_restos_cementerio_destino = forms.CharField(
        label="Nombre del cementerio al que se dirigen los restos",
        max_length=180,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Cementerio de destino"}),
    )
    # 3. Traslado de cenizas
    traslado_cenizas_cementerio_cremacion = forms.CharField(
        label="Nombre del cementerio donde se realizó la cremación",
        max_length=180,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Cementerio o crematorio"}),
    )
    traslado_cenizas_fecha_inhumacion = forms.DateField(
        label="Fecha de inhumación",
        required=False,
        widget=forms.DateInput(attrs={"type": "date", "max": timezone.localdate().isoformat()}),
    )

    def __init__(self, *args, solicitud=None, **kwargs):
        self.solicitud = solicitud
        LicenciaTipo.asegurar_catalogo()
        initial = kwargs.setdefault("initial", {})
        if solicitud and not args:
            codigos = solicitud.codigos_licencias
            if codigos:
                initial.setdefault("licencias", codigos)
            initial.setdefault("inhumacion_parque_cementerial", solicitud.parque_cementerial)
            exh = getattr(solicitud, "datos_exhumacion", None)
            if exh:
                initial.setdefault("exhumacion_sector", exh.sector)
                initial.setdefault("exhumacion_boveda", exh.boveda)
                initial.setdefault("exhumacion_bloque", exh.bloque)
            tr = getattr(solicitud, "datos_traslado_restos", None)
            if tr:
                initial.setdefault("traslado_restos_fecha_inhumacion", tr.fecha_inhumacion)
                initial.setdefault("traslado_restos_cementerio_origen", tr.cementerio_origen)
                initial.setdefault("traslado_restos_tipo_destino", tr.tipo_cementerio_destino)
                initial.setdefault("traslado_restos_cementerio_destino", tr.cementerio_destino)
            tc = getattr(solicitud, "datos_traslado_cenizas", None)
            if tc:
                initial.setdefault("traslado_cenizas_cementerio_cremacion", tc.cementerio_cremacion)
                initial.setdefault("traslado_cenizas_fecha_inhumacion", tc.fecha_inhumacion)
        super().__init__(*args, **kwargs)

    def clean(self):
        datos = super().clean()
        seleccionadas = set(datos.get("licencias") or [])
        if not seleccionadas:
            return datos

        if LicenciaTipo.Codigo.INHUMACION in seleccionadas and len(seleccionadas) > 1:
            self.add_error(
                "licencias",
                "La licencia de inhumación se tramita de manera individual y no está enlazada a requerir otra licencia en la misma solicitud.",
            )

        if LicenciaTipo.Codigo.INHUMACION in seleccionadas:
            parque = (datos.get("inhumacion_parque_cementerial") or "").strip() or (
                self.solicitud.parque_cementerial.strip() if self.solicitud and self.solicitud.parque_cementerial else ""
            )
            if not parque:
                self.add_error("inhumacion_parque_cementerial", "Indica el parque cementerial donde será sepultado.")
            else:
                datos["inhumacion_parque_cementerial"] = parque

        if LicenciaTipo.Codigo.EXHUMACION in seleccionadas:
            for campo, nombre in [
                ("exhumacion_sector", "el sector"),
                ("exhumacion_boveda", "la bóveda"),
                ("exhumacion_bloque", "el bloque"),
            ]:
                if not (datos.get(campo) or "").strip():
                    self.add_error(campo, f"Ingresa {nombre} de la bóveda para la licencia de exhumación.")

        if LicenciaTipo.Codigo.TRASLADO_RESTOS in seleccionadas:
            if not datos.get("traslado_restos_fecha_inhumacion"):
                self.add_error("traslado_restos_fecha_inhumacion", "Ingresa la fecha de inhumación.")
            if not (datos.get("traslado_restos_cementerio_origen") or "").strip():
                self.add_error("traslado_restos_cementerio_origen", "Ingresa el cementerio donde están los restos.")
            if not (datos.get("traslado_restos_tipo_destino") or "").strip():
                self.add_error("traslado_restos_tipo_destino", "Selecciona el tipo de cementerio de destino.")
            if not (datos.get("traslado_restos_cementerio_destino") or "").strip():
                self.add_error("traslado_restos_cementerio_destino", "Ingresa el nombre del cementerio al que se dirigen los restos.")

        if LicenciaTipo.Codigo.TRASLADO_CENIZAS in seleccionadas:
            if not (datos.get("traslado_cenizas_cementerio_cremacion") or "").strip():
                self.add_error("traslado_cenizas_cementerio_cremacion", "Ingresa el nombre del cementerio donde se realizó la cremación.")
            if not datos.get("traslado_cenizas_fecha_inhumacion"):
                self.add_error("traslado_cenizas_fecha_inhumacion", "Ingresa la fecha de inhumación.")

        return datos

    def save(self):
        seleccionadas = set(self.cleaned_data["licencias"])
        tipos_objs = LicenciaTipo.objects.filter(codigo__in=seleccionadas)
        self.solicitud.licencias.set(tipos_objs)

        if LicenciaTipo.Codigo.INHUMACION in seleccionadas:
            parque = (self.cleaned_data.get("inhumacion_parque_cementerial") or "").strip()
            if parque:
                self.solicitud.parque_cementerial = parque
                self.solicitud.save(update_fields=["parque_cementerial", "actualizada_en"])

        if LicenciaTipo.Codigo.EXHUMACION in seleccionadas:
            ExhumacionDatos.objects.update_or_create(
                solicitud=self.solicitud,
                defaults={
                    "sector": self.cleaned_data["exhumacion_sector"].strip(),
                    "boveda": self.cleaned_data["exhumacion_boveda"].strip(),
                    "bloque": self.cleaned_data["exhumacion_bloque"].strip(),
                },
            )
        else:
            ExhumacionDatos.objects.filter(solicitud=self.solicitud).delete()

        if LicenciaTipo.Codigo.TRASLADO_RESTOS in seleccionadas:
            TrasladoRestosDatos.objects.update_or_create(
                solicitud=self.solicitud,
                defaults={
                    "fecha_inhumacion": self.cleaned_data["traslado_restos_fecha_inhumacion"],
                    "cementerio_origen": self.cleaned_data["traslado_restos_cementerio_origen"].strip(),
                    "tipo_cementerio_destino": self.cleaned_data["traslado_restos_tipo_destino"],
                    "cementerio_destino": self.cleaned_data["traslado_restos_cementerio_destino"].strip(),
                },
            )
        else:
            TrasladoRestosDatos.objects.filter(solicitud=self.solicitud).delete()

        if LicenciaTipo.Codigo.TRASLADO_CENIZAS in seleccionadas:
            TrasladoCenizasDatos.objects.update_or_create(
                solicitud=self.solicitud,
                defaults={
                    "cementerio_cremacion": self.cleaned_data["traslado_cenizas_cementerio_cremacion"].strip(),
                    "fecha_inhumacion": self.cleaned_data["traslado_cenizas_fecha_inhumacion"],
                },
            )
        else:
            TrasladoCenizasDatos.objects.filter(solicitud=self.solicitud).delete()


class SoportesForm(FormularioBase):
    def __init__(self, *args, solicitud=None, **kwargs):
        self.solicitud = solicitud
        super().__init__(*args, **kwargs)
        for tipo in solicitud.soportes_requeridos:
            self.fields[tipo] = forms.FileField(
                label=Soporte.Tipo(tipo).label,
                required=False,
                widget=forms.ClearableFileInput(attrs={"accept": "application/pdf,.pdf", "class": "file-control"}),
            )

    def clean(self):
        datos = super().clean()
        for tipo in self.solicitud.soportes_requeridos:
            archivo = datos.get(tipo)
            if archivo:
                if not archivo.name.lower().endswith(".pdf") or archivo.content_type not in ("application/pdf", "application/octet-stream"):
                    self.add_error(tipo, "Carga un archivo en formato PDF.")
                elif archivo.size > 10 * 1024 * 1024:
                    self.add_error(tipo, "El archivo no puede superar 10 MB.")
        return datos


class ResumenForm(FormularioBase):
    acepta_tratamiento = forms.BooleanField(
        required=True,
        label="Acepto la política de tratamiento de datos personales y autorizo su uso para gestionar este trámite.",
        error_messages={"required": "Debes aceptar la política de tratamiento de datos."},
    )
    declara_veracidad = forms.BooleanField(
        required=True,
        label="Declaro bajo juramento que la información y los documentos aportados son veraces y no constituyen falsificación.",
        error_messages={"required": "Debes realizar la declaración de veracidad."},
    )


class ConsultaForm(FormularioBase):
    radicado = forms.CharField(label="Número de radicado", max_length=24, widget=forms.TextInput(attrs={"placeholder": "LC-2026-000001"}))
    documento = forms.CharField(label="Documento del solicitante", max_length=30, widget=forms.TextInput(attrs={"placeholder": "Número de documento"}))


class ObservacionForm(FormularioBase):
    observaciones = forms.CharField(
        label="Observaciones o motivo de rechazo para el ciudadano",
        required=True,
        widget=forms.Textarea(attrs={"rows": 4, "placeholder": "Describe el motivo de observación o rechazo de la solicitud."}),
        max_length=2000,
    )
