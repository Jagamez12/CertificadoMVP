import re
from django import forms
from django.utils import timezone
from .models import SolicitudArriendo, SoporteArriendo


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


class IdentidadArriendoForm(ModeloBase):
    class Meta:
        model = SolicitudArriendo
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


class MetodoArriendoForm(ModeloBase):
    class Meta:
        model = SolicitudArriendo
        fields = ["metodo_validacion"]
        labels = {"metodo_validacion": "¿Dónde quieres recibir el código?"}
        widgets = {"metodo_validacion": forms.RadioSelect}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["metodo_validacion"].required = True
        self.fields["metodo_validacion"].choices = SolicitudArriendo.MetodoValidacion.choices


class VerificacionArriendoForm(FormularioBase):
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


class FallecidoArriendoForm(ModeloBase):
    es_trasladado_fuera = forms.TypedChoiceField(
        label="¿Es trasladado por fuera de Cartagena?",
        choices=[("False", "No"), ("True", "Sí")],
        coerce=lambda x: str(x) == "True",
        widget=forms.Select(attrs={"class": "control"}),
        required=False,
    )

    class Meta:
        model = SolicitudArriendo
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
            "parque_cementerial": "Parque cementerial donde será sepultado",
            "acta_defuncion": "Número de certificado / acta de defunción",
        }
        widgets = {
            "fallecido_nombre": forms.TextInput(attrs={"placeholder": "Nombres y apellidos completos"}),
            "parentesco": forms.TextInput(attrs={"placeholder": "Ej. Madre, padre, hijo(a), cónyuge"}),
            "fecha_nacimiento": forms.DateInput(attrs={"type": "date", "max": timezone.localdate().isoformat()}),
            "fecha_defuncion": forms.DateInput(attrs={"type": "date", "max": timezone.localdate().isoformat()}),
            "parque_cementerial": forms.TextInput(attrs={"placeholder": "Ej. Cementerio Olaya, Manga, Ternera o Albornoz"}),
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
            "parque_cementerial",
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


class SoportesArriendoForm(FormularioBase):
    def __init__(self, *args, solicitud=None, **kwargs):
        self.solicitud = solicitud
        super().__init__(*args, **kwargs)
        for tipo in solicitud.soportes_requeridos:
            self.fields[tipo] = forms.FileField(
                label=SoporteArriendo.Tipo(tipo).label,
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


class ResumenArriendoForm(FormularioBase):
    acepta_tratamiento = forms.BooleanField(
        required=True,
        label="Acepto la política de tratamiento de datos personales y autorizo su uso para gestionar este trámite de arriendo y la licencia de inhumación.",
        error_messages={"required": "Debes aceptar la política de tratamiento de datos."},
    )
    declara_veracidad = forms.BooleanField(
        required=True,
        label="Declaro bajo juramento que la información y los documentos aportados son veraces y no constituyen falsificación.",
        error_messages={"required": "Debes realizar la declaración de veracidad."},
    )


class ConsultaArriendoForm(FormularioBase):
    radicado = forms.CharField(label="Número de radicado", max_length=24, widget=forms.TextInput(attrs={"placeholder": "AR-2026-000001"}))
    documento = forms.CharField(label="Documento del solicitante", max_length=30, widget=forms.TextInput(attrs={"placeholder": "Número de documento"}))


class ElementoSepulcralForm(ModeloBase):
    class Meta:
        model = SolicitudArriendo
        fields = ["tipo_elemento", "cementerio", "sector", "numero_elemento"]
        labels = {
            "tipo_elemento": "Tipo de elemento sepulcral",
            "cementerio": "Cementerio",
            "sector": "Sector",
            "numero_elemento": "Número del elemento",
        }
        widgets = {
            "sector": forms.TextInput(attrs={"placeholder": "Ej. Sector San Pedro / Manzana B"}),
            "numero_elemento": forms.TextInput(attrs={"placeholder": "Ej. B-104 o P-22"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.required = True


class RechazoArriendoForm(FormularioBase):
    motivo_rechazo = forms.CharField(
        label="Motivo del rechazo de la solicitud",
        required=True,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Indica al ciudadano el motivo del rechazo de la solicitud."}),
        max_length=2000,
    )


class PagoSimuladoForm(FormularioBase):
    METODOS = [
        ("PSE", "PSE - Débito desde cuenta bancaria (Simulación)"),
        ("TARJETA", "Tarjeta de crédito o débito (Simulación)"),
        ("CORRESPONSAL", "Pago en corresponsal autorizado (Simulación)"),
    ]
    metodo_pago = forms.ChoiceField(
        label="Método de pago (Simulación MVP)",
        choices=METODOS,
        widget=forms.RadioSelect,
        initial="PSE",
    )
