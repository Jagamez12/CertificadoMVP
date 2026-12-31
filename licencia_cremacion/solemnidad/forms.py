import re
from django import forms
from django.utils import timezone
from .models import SolicitudSolemnidad, SoporteSolemnidad


class FormularioBase(forms.Form):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, (forms.CheckboxInput, forms.RadioSelect)):
                continue
            field.widget.attrs.setdefault("class", "control")
            field.widget.attrs.setdefault("autocomplete", "off")


class ModeloBase(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, (forms.CheckboxInput, forms.RadioSelect)):
                continue
            field.widget.attrs.setdefault("class", "control")


class IdentidadSolemnidadForm(ModeloBase):
    class Meta:
        model = SolicitudSolemnidad
        fields = [
            "solicitante_nombre",
            "solicitante_tipo_documento",
            "solicitante_numero_documento",
            "celular",
            "correo",
        ]
        labels = {
            "solicitante_nombre": "Nombre y apellido del solicitante / responsable",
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


class MetodoSolemnidadForm(ModeloBase):
    class Meta:
        model = SolicitudSolemnidad
        fields = ["metodo_validacion"]
        labels = {"metodo_validacion": "¿Dónde quieres recibir el código?"}
        widgets = {"metodo_validacion": forms.RadioSelect}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["metodo_validacion"].required = True
        self.fields["metodo_validacion"].choices = SolicitudSolemnidad.MetodoValidacion.choices


class VerificacionSolemnidadForm(FormularioBase):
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


class FallecidoSolemnidadForm(ModeloBase):
    es_trasladado_fuera = forms.TypedChoiceField(
        label="¿Es trasladado por fuera de Cartagena?",
        choices=[("False", "No"), ("True", "Sí")],
        coerce=lambda x: str(x) == "True",
        widget=forms.Select(attrs={"class": "control"}),
        required=False,
    )

    class Meta:
        model = SolicitudSolemnidad
        fields = [
            "condicion_solemnidad",
            "fallecido_nombre",
            "fallecido_tipo_documento",
            "fallecido_numero_documento",
            "parentesco",
            "fecha_defuncion",
            "acta_defuncion",
            "solicita_inhumacion",
            "fallecido_sexo",
            "fecha_nacimiento",
            "tipo_fallecimiento",
            "es_trasladado_fuera",
            "parque_cementerial",
        ]
        labels = {
            "condicion_solemnidad": "Condición del beneficiario (Servicio de Solemnidad)",
            "fallecido_nombre": "Nombre y apellido del fallecido",
            "fallecido_tipo_documento": "Tipo de documento del fallecido",
            "fallecido_numero_documento": "Número de documento",
            "parentesco": "Parentesco o relación con el fallecido",
            "fecha_defuncion": "Fecha de fallecimiento",
            "acta_defuncion": "Número de certificado / acta de defunción",
            "solicita_inhumacion": "¿Desea solicitar también la licencia de inhumación?",
            "fallecido_sexo": "Sexo del fallecido",
            "fecha_nacimiento": "Fecha de nacimiento",
            "tipo_fallecimiento": "Tipo de muerte",
            "parque_cementerial": "Parque cementerial donde será sepultado",
        }
        widgets = {
            "fallecido_nombre": forms.TextInput(attrs={"placeholder": "Nombres y apellidos completos"}),
            "parentesco": forms.TextInput(attrs={"placeholder": "Ej. Familiar, vecino, responsable institucional"}),
            "fecha_defuncion": forms.DateInput(attrs={"type": "date", "max": timezone.localdate().isoformat()}),
            "acta_defuncion": forms.TextInput(attrs={"placeholder": "Número registrado en el acta de defunción"}),
            "fecha_nacimiento": forms.DateInput(attrs={"type": "date", "max": timezone.localdate().isoformat()}),
            "parque_cementerial": forms.TextInput(attrs={"placeholder": "Nombre del parque cementerial o cementerio"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.initial["es_trasladado_fuera"] = "True" if self.instance.es_trasladado_fuera else "False"
        else:
            self.initial["es_trasladado_fuera"] = "False"
        obligatorios = [
            "condicion_solemnidad",
            "fallecido_nombre",
            "fallecido_tipo_documento",
            "fallecido_numero_documento",
            "parentesco",
            "fecha_defuncion",
        ]
        for campo in obligatorios:
            self.fields[campo].required = True

    def clean(self):
        datos = super().clean()
        fdef = datos.get("fecha_defuncion")
        if fdef and fdef > timezone.localdate():
            self.add_error("fecha_defuncion", "La fecha de fallecimiento no puede estar en el futuro.")

        if datos.get("solicita_inhumacion"):
            if not datos.get("fallecido_sexo"):
                self.add_error("fallecido_sexo", "Selecciona el sexo para la licencia de inhumación.")
            if not datos.get("fecha_nacimiento"):
                self.add_error("fecha_nacimiento", "Ingresa la fecha de nacimiento para la licencia de inhumación.")
            if not datos.get("tipo_fallecimiento"):
                self.add_error("tipo_fallecimiento", "Selecciona el tipo de muerte para la licencia de inhumación.")
            if not (datos.get("parque_cementerial") or "").strip():
                self.add_error("parque_cementerial", "Indica el parque cementerial donde será sepultado.")
            fnac = datos.get("fecha_nacimiento")
            if fnac and fnac > timezone.localdate():
                self.add_error("fecha_nacimiento", "La fecha de nacimiento no puede estar en el futuro.")
            if fnac and fdef and fnac > fdef:
                self.add_error("fecha_nacimiento", "La fecha de nacimiento no puede ser posterior a la fecha de fallecimiento.")
        if datos.get("es_trasladado_fuera") in ("", None):
            datos["es_trasladado_fuera"] = False
        return datos


class SoportesSolemnidadForm(FormularioBase):
    def __init__(self, *args, solicitud=None, **kwargs):
        self.solicitud = solicitud
        super().__init__(*args, **kwargs)
        for tipo in solicitud.soportes_requeridos:
            self.fields[tipo] = forms.FileField(
                label=SoporteSolemnidad.Tipo(tipo).label,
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


class ResumenSolemnidadForm(FormularioBase):
    acepta_tratamiento = forms.BooleanField(
        required=True,
        label="Acepto la política de tratamiento de datos personales y autorizo su uso para gestionar el servicio de solemnidad.",
        error_messages={"required": "Debes aceptar la política de tratamiento de datos."},
    )
    declara_veracidad = forms.BooleanField(
        required=True,
        label="Declaro bajo juramento que la información y los documentos aportados son veraces y entiendo que el servicio incluye únicamente ataúd, féretro y flores (no incluye bóveda ni lote).",
        error_messages={"required": "Debes realizar la declaración de veracidad."},
    )


class ConsultaSolemnidadForm(FormularioBase):
    radicado = forms.CharField(label="Número de radicado", max_length=24, widget=forms.TextInput(attrs={"placeholder": "SO-2026-000001"}))
    documento = forms.CharField(label="Documento del solicitante", max_length=30, widget=forms.TextInput(attrs={"placeholder": "Número de documento"}))


class RechazoSolemnidadForm(FormularioBase):
    motivo_rechazo = forms.CharField(
        label="Motivo del rechazo",
        required=True,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Describe el motivo del rechazo o irregularidad detectada."}),
        max_length=2000,
    )


class ImplementosEntregaForm(ModeloBase):
    class Meta:
        model = SolicitudSolemnidad
        fields = ["incluye_ataud", "incluye_feretro", "incluye_flores", "detalle_implementos"]
        labels = {
            "incluye_ataud": "Ataúd",
            "incluye_feretro": "Féretro",
            "incluye_flores": "Arreglo floral (flores)",
            "detalle_implementos": "Detalle / observaciones de los implementos entregados",
        }
        widgets = {
            "detalle_implementos": forms.Textarea(attrs={"rows": 3}),
        }


class FirmaDigitalForm(FormularioBase):
    firma_nombre = forms.CharField(
        label="Nombre completo de quien firma",
        max_length=180,
        required=True,
        widget=forms.TextInput(attrs={"placeholder": "Escribe tu nombre completo"}),
    )
    firma_data_url = forms.CharField(widget=forms.HiddenInput(), required=False)
    confirma_entrega = forms.BooleanField(
        required=True,
        label="Confirmo que recibo a satisfacción los implementos descritos (ataúd, féretro y flores) y entiendo que no incluye bóveda ni lote.",
        error_messages={"required": "Debes confirmar la recepción de los implementos."},
    )


class EvidenciaFunerariaForm(FormularioBase):
    evidencia_archivo = forms.FileField(
        label="Archivo de evidencia (PDF o imagen JPG/PNG)",
        required=True,
        widget=forms.ClearableFileInput(attrs={"accept": ".pdf,image/*", "class": "file-control"}),
    )
    evidencia_observacion = forms.CharField(
        label="Observación de cierre del servicio",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Notas de entrega o cierre del servicio funerario."}),
        max_length=1000,
    )

    def clean_evidencia_archivo(self):
        archivo = self.cleaned_data["evidencia_archivo"]
        ext = archivo.name.lower().rsplit(".", 1)[-1] if "." in archivo.name else ""
        if ext not in ("pdf", "jpg", "jpeg", "png", "webp"):
            raise forms.ValidationError("Carga un archivo PDF o imagen (JPG, PNG, WEBP).")
        if archivo.size > 10 * 1024 * 1024:
            raise forms.ValidationError("El archivo no puede superar 10 MB.")
        return archivo
