from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from .models import SolicitudSolemnidad, SoporteSolemnidad

PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\n%%EOF"
PNG_1X1_B64 = (
    "data:image/png;base64,"
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


def archivo(nombre="soporte.pdf"):
    return SimpleUploadedFile(nombre, PDF, content_type="application/pdf")


class SolemnidadTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_user("oficial_sol", password="Segura2026!", is_staff=True)
        grupo, _ = Group.objects.get_or_create(name="Funeraria")
        self.funeraria = User.objects.create_user("funeraria_demo", password="Segura2026!", is_staff=False)
        self.funeraria.groups.add(grupo)

    def _crear_solicitud(self, condicion="POBREZA_EXTREMA", solicita_inhumacion=False, **extra):
        self.client.post(reverse("solemnidad:tramite"))
        self.client.post(reverse("solemnidad:tramite_paso", args=[2]), {
            "solicitante_nombre": "Juana Gómez",
            "solicitante_tipo_documento": "CC",
            "solicitante_numero_documento": "77889900",
            "celular": "3005554433",
            "correo": "juana@example.com",
        })
        self.client.post(reverse("solemnidad:tramite_paso", args=[3]), {"metodo_validacion": "CORREO"})
        self.client.post(reverse("solemnidad:tramite_paso", args=[4]), {"codigo": "112233"})
        paso5 = {
            "condicion_solemnidad": condicion,
            "fallecido_nombre": "Pedro Gómez",
            "fallecido_tipo_documento": "CC",
            "fallecido_numero_documento": "11223344",
            "parentesco": "Hermano",
            "fecha_defuncion": "2026-12-20",
            "acta_defuncion": "ACT-SOL-01",
            "es_trasladado_fuera": "False",
        }
        if solicita_inhumacion:
            paso5.update({
                "solicita_inhumacion": "on",
                "fallecido_sexo": "MASCULINO",
                "fecha_nacimiento": "1960-01-01",
                "tipo_fallecimiento": "NATURAL",
                "parque_cementerial": "Olaya",
            })
        paso5.update(extra)
        self.client.post(reverse("solemnidad:tramite_paso", args=[5]), paso5)

        solicitud = SolicitudSolemnidad.objects.get()
        soportes = {tipo: archivo(f"{tipo.lower()}.pdf") for tipo in solicitud.soportes_requeridos}
        self.client.post(reverse("solemnidad:tramite_paso", args=[6]), soportes)
        self.client.post(reverse("solemnidad:tramite_paso", args=[7]), {"acepta_tratamiento": "on", "declara_veracidad": "on"})
        solicitud.refresh_from_db()
        return solicitud

    def test_soportes_por_cada_condicion(self):
        esperados = {
            "POBREZA_EXTREMA": {"ACTA", "SISBEN_ADRES", "ID_FALLECIDO", "ID_SOLICITANTE", "RECIBO_SERVICIOS"},
            "HABITANTE_CALLE": {"ACTA", "SISBEN_ADRES", "ID_FALLECIDO", "ID_SOLICITANTE", "CERT_INDIGENCIA"},
            "ABANDONO": {"ACTA", "ID_FALLECIDO", "ID_SOLICITANTE", "RECIBO_SERVICIOS"},
            "EXTRANJERO_RESIDENTE": {"ACTA", "SISBEN_VECINDAD", "ID_FALLECIDO", "ID_SOLICITANTE", "RECIBO_SERVICIOS"},
        }
        for cond, reqs in esperados.items():
            sol = SolicitudSolemnidad(condicion_solemnidad=cond)
            self.assertEqual(set(sol.soportes_requeridos), reqs)

    def test_solemnidad_con_inhumacion_agrega_soportes_y_crea_dadis(self):
        sol = self._crear_solicitud(
            condicion="ABANDONO",
            solicita_inhumacion=True,
            tipo_fallecimiento="NO_NATURAL",
            es_trasladado_fuera="True",
        )
        self.assertIn("FISCALIA", sol.soportes_requeridos)
        self.assertIn("LICENCIA_TRASLADO", sol.soportes_requeridos)
        self.assertEqual(sol.soportes.count(), 6)

        self.client.login(username="oficial_sol", password="Segura2026!")
        for sop in sol.soportes.all():
            self.client.post(reverse("solemnidad:funcionario_detalle", args=[sol.pk]), {
                "accion": "soporte",
                "soporte_id": sop.pk,
                "estado_soporte": "APROBADO",
            })
        self.client.post(reverse("solemnidad:funcionario_detalle", args=[sol.pk]), {"accion": "aprobar"})
        sol.refresh_from_db()
        self.assertEqual(sol.estado, SolicitudSolemnidad.Estado.EN_FUNERARIA)
        self.assertIsNotNone(sol.solicitud_dadis)

    def test_flujo_completo_funcionario_funeraria_firma_y_evidencia(self):
        sol = self._crear_solicitud(condicion="EXTRANJERO_RESIDENTE")
        self.client.login(username="oficial_sol", password="Segura2026!")
        for sop in sol.soportes.all():
            self.client.post(reverse("solemnidad:funcionario_detalle", args=[sol.pk]), {
                "accion": "soporte",
                "soporte_id": sop.pk,
                "estado_soporte": "APROBADO",
            })
        self.client.post(reverse("solemnidad:funcionario_detalle", args=[sol.pk]), {"accion": "aprobar"})
        self.client.logout()

        # Funeraria reemplaza un soporte como ayuda al usuario y luego emite acta
        self.client.login(username="funeraria_demo", password="Segura2026!")
        sop = sol.soportes.first()
        self.client.post(reverse("solemnidad:funeraria_detalle", args=[sol.pk]), {
            "accion": "reemplazar_soporte",
            "soporte_id": sop.pk,
            "nuevo_archivo": archivo("corregido.pdf"),
        })
        sop.refresh_from_db()
        self.assertTrue(sop.reemplazado_por_funeraria)

        self.client.post(reverse("solemnidad:funeraria_detalle", args=[sol.pk]), {
            "accion": "emitir_acta",
            "incluye_ataud": "on",
            "incluye_feretro": "on",
            "incluye_flores": "on",
            "detalle_implementos": "Ataúd, féretro y flores (no incluye bóveda ni lote).",
        })
        sol.refresh_from_db()
        self.assertEqual(sol.estado, SolicitudSolemnidad.Estado.PENDIENTE_FIRMA)
        self.assertTrue(sol.numero_acta.startswith("SOL-"))

        # Ciudadano firma digitalmente
        self.client.logout()
        self.client.post(reverse("solemnidad:firmar_acta", args=[sol.uuid]), {
            "firma_nombre": "Juana Gómez",
            "firma_data_url": PNG_1X1_B64,
            "confirma_entrega": "on",
        })
        sol.refresh_from_db()
        self.assertEqual(sol.estado, SolicitudSolemnidad.Estado.FIRMADA)

        pdf_resp = self.client.get(reverse("solemnidad:descargar_acta_ciudadano", args=[sol.uuid]))
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp["Content-Type"], "application/pdf")

        # Funeraria sube evidencia y finaliza servicio
        self.client.login(username="funeraria_demo", password="Segura2026!")
        self.client.post(reverse("solemnidad:funeraria_detalle", args=[sol.pk]), {
            "accion": "subir_evidencia",
            "evidencia_archivo": archivo("evidencia_entrega.pdf"),
            "evidencia_observacion": "Entrega realizada a satisfacción.",
        })
        sol.refresh_from_db()
        self.assertEqual(sol.estado, SolicitudSolemnidad.Estado.FINALIZADA)
