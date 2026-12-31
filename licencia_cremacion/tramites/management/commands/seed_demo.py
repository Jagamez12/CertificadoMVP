from datetime import date
from io import BytesIO
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone
from reportlab.pdfgen import canvas
from tramites.models import EventoRevision, LicenciaTipo, Solicitud, Soporte


def pdf_demo(titulo):
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.setTitle(titulo)
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(72, 740, "DOCUMENTO DE DEMOSTRACIÓN")
    pdf.setFont("Helvetica", 12)
    pdf.drawString(72, 700, titulo)
    pdf.setFont("Helvetica", 9)
    pdf.drawString(72, 675, "Archivo generado únicamente para probar el MVP.")
    pdf.save()
    return ContentFile(buffer.getvalue(), name=f"{titulo}.pdf")


class Command(BaseCommand):
    help = "Crea el funcionario y expedientes de demostración (idempotente)."

    def handle(self, *args, **options):
        LicenciaTipo.asegurar_catalogo()
        cremacion = LicenciaTipo.objects.get(codigo=LicenciaTipo.Codigo.CREMACION)
        User = get_user_model()
        funcionario, _ = User.objects.get_or_create(username="funcionario", defaults={"first_name": "Laura", "last_name": "Gómez", "email": "funcionario@demo.gov.co", "is_staff": True})
        funcionario.is_staff = True
        funcionario.is_active = True
        funcionario.set_password("ClaveDemo2026!")
        funcionario.save()

        grupo_funeraria, _ = Group.objects.get_or_create(name="Funeraria")
        funeraria, _ = User.objects.get_or_create(
            username="funeraria",
            defaults={"first_name": "Funeraria", "last_name": "Cartagena Demo", "email": "funeraria@demo.gov.co", "is_staff": False},
        )
        funeraria.is_active = True
        funeraria.set_password("ClaveDemo2026!")
        funeraria.save()
        funeraria.groups.add(grupo_funeraria)

        casos = [
            dict(radicado="LC-2026-100001", estado="RADICADA", solicitante_nombre="Ana María Torres", solicitante_numero_documento="1020304050", fallecido_nombre="Carlos Torres Ruiz", fallecido_numero_documento="79345678", parentesco="Padre", tipo_fallecimiento="NATURAL"),
            dict(radicado="LC-2026-100002", estado="EN_REVISION", solicitante_nombre="Luis Carlos Pérez", solicitante_numero_documento="80123456", fallecido_nombre="Elena Pérez Mora", fallecido_numero_documento="35467891", parentesco="Madre", tipo_fallecimiento="NO_NATURAL"),
            dict(radicado="LC-2026-100003", estado="OBSERVADA", solicitante_nombre="Julián Rodríguez", solicitante_numero_documento="1032456789", fallecido_nombre="Recién nacido Rodríguez", fallecido_tipo_documento="RN", fallecido_numero_documento="RN-00982", parentesco="Hijo", tipo_fallecimiento="ESTUDIO", observaciones="El certificado de recién nacido vivo no es legible. Por favor, revisa el soporte."),
            dict(radicado="LC-2026-100004", estado="EXPEDIDA", solicitante_nombre="María Fernanda Díaz", solicitante_numero_documento="52987654", fallecido_nombre="Jorge Díaz León", fallecido_numero_documento="17654321", parentesco="Cónyuge", tipo_fallecimiento="NATURAL"),
        ]
        for index, datos in enumerate(casos):
            if Solicitud.objects.filter(radicado=datos["radicado"]).exists():
                continue
            datos.setdefault("fallecido_tipo_documento", "CC")
            solicitud = Solicitud.objects.create(
                **datos,
                solicitante_tipo_documento="CC",
                celular="3001234567",
                correo=f"ciudadano{index + 1}@example.com",
                metodo_validacion="CORREO",
                identidad_verificada=True,
                fecha_defuncion=date(2026, 10, 20 + (index % 4)),
                acta_defuncion=f"AD-2026-{5500 + index}",
                acepta_tratamiento=True,
                declara_veracidad=True,
                radicada_en=timezone.now(),
                revisada_por=funcionario if datos["estado"] != "RADICADA" else None,
                expedida_en=timezone.now() if datos["estado"] == "EXPEDIDA" else None,
                expedida_por=funcionario if datos["estado"] == "EXPEDIDA" else None,
                numero_certificado="CLC-2026-100004" if datos["estado"] == "EXPEDIDA" else None,
                paso_actual=8,
                paso_maximo=8,
            )
            solicitud.licencias.add(cremacion)
            for pos, tipo in enumerate(solicitud.soportes_requeridos):
                soporte = Soporte(solicitud=solicitud, tipo=tipo, nombre_original=f"{tipo.lower()}.pdf", verificado=datos["estado"] == "EXPEDIDA" or (datos["estado"] == "EN_REVISION" and pos == 0), revisado_en=timezone.now() if datos["estado"] == "EXPEDIDA" else None)
                soporte.archivo.save(f"{tipo.lower()}.pdf", pdf_demo(Soporte.Tipo(tipo).label), save=True)
            EventoRevision.objects.create(solicitud=solicitud, funcionario=funcionario if datos["estado"] != "RADICADA" else None, accion="Solicitud radicada", detalle=solicitud.radicado)
            if datos["estado"] == "EXPEDIDA":
                EventoRevision.objects.create(solicitud=solicitud, funcionario=funcionario, accion="Certificado expedido", detalle=solicitud.numero_certificado)
        self.stdout.write(self.style.SUCCESS("Datos demo listos. Usuario: funcionario / ClaveDemo2026!"))
