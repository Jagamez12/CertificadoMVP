from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from .models import SolicitudArriendo, SoporteArriendo

PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\n%%EOF"


def archivo(nombre="soporte.pdf"):
    return SimpleUploadedFile(nombre, PDF, content_type="application/pdf")


class ArriendoFlujoCompletoTests(TestCase):
    def setUp(self):
        self.staff = get_user_model().objects.create_user("oficial_arriendo", password="Segura2026!", is_staff=True)

    def _crear_solicitud_ciudadano(self, **fallecido_extra):
        self.client.post(reverse("arriendo:tramite"))
        self.client.post(reverse("arriendo:tramite_paso", args=[2]), {
            "solicitante_nombre": "María Pérez",
            "solicitante_tipo_documento": "CC",
            "solicitante_numero_documento": "45678901",
            "celular": "3009876543",
            "correo": "maria@example.com",
        })
        self.client.post(reverse("arriendo:tramite_paso", args=[3]), {"metodo_validacion": "CORREO"})
        self.client.post(reverse("arriendo:tramite_paso", args=[4]), {"codigo": "112233"})
        datos_fall = {
            "fallecido_nombre": "Carlos Pérez",
            "fallecido_tipo_documento": "CC",
            "fallecido_numero_documento": "1234567",
            "fallecido_sexo": "MASCULINO",
            "fecha_nacimiento": "1952-03-15",
            "fecha_defuncion": "2026-11-20",
            "tipo_fallecimiento": "NATURAL",
            "parentesco": "Hija",
            "es_trasladado_fuera": "False",
            "parque_cementerial": "Olaya",
            "acta_defuncion": "ACT-9988",
        }
        datos_fall.update(fallecido_extra)
        self.client.post(reverse("arriendo:tramite_paso", args=[5]), datos_fall)
        soportes = {
            "ACTA": archivo("acta.pdf"),
            "ID_SOLICITANTE": archivo("sol.pdf"),
            "ID_FALLECIDO": archivo("fall.pdf"),
        }
        if datos_fall.get("es_trasladado_fuera") == "True":
            soportes["LICENCIA_TRASLADO"] = archivo("traslado.pdf")
        if datos_fall.get("tipo_fallecimiento") == "NO_NATURAL":
            soportes["FISCALIA"] = archivo("fiscalia.pdf")
        self.client.post(reverse("arriendo:tramite_paso", args=[6]), soportes)
        self.client.post(reverse("arriendo:tramite_paso", args=[7]), {"acepta_tratamiento": "on", "declara_veracidad": "on"})
        return SolicitudArriendo.objects.get()

    def test_portal_muestra_ambos_formularios(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, reverse("tramite"))
        self.assertContains(response, reverse("arriendo:tramite"))

    def test_documentos_situacionales_inhumacion(self):
        solicitud = self._crear_solicitud_ciudadano(es_trasladado_fuera="True", tipo_fallecimiento="NO_NATURAL")
        self.assertEqual(solicitud.estado, SolicitudArriendo.Estado.RADICADA)
        self.assertIn("LICENCIA_TRASLADO", solicitud.soportes_requeridos)
        self.assertIn("FISCALIA", solicitud.soportes_requeridos)
        self.assertEqual(solicitud.soportes.count(), 5)

    def test_documento_rechazado_impide_aprobar_y_muestra_motivo(self):
        solicitud = self._crear_solicitud_ciudadano()
        self.client.login(username="oficial_arriendo", password="Segura2026!")

        soporte = solicitud.soportes.first()
        self.client.post(reverse("arriendo:funcionario_detalle", args=[solicitud.pk]), {
            "accion": "soporte",
            "soporte_id": soporte.pk,
            "estado_soporte": "RECHAZADO",
            "observacion": "El PDF está borroso.",
        })
        self.client.post(reverse("arriendo:funcionario_detalle", args=[solicitud.pk]), {
            "accion": "elemento",
            "tipo_elemento": "BOVEDA",
            "cementerio": "OLAYA",
            "sector": "Sector A",
            "numero_elemento": "B-10",
        })
        self.client.post(reverse("arriendo:funcionario_detalle", args=[solicitud.pk]), {"accion": "aprobar"})
        solicitud.refresh_from_db()
        self.assertEqual(solicitud.estado, SolicitudArriendo.Estado.DOCS_RECHAZADOS)
        self.assertIsNone(solicitud.solicitud_dadis)

        resp_consulta = self.client.post(reverse("arriendo:consulta"), {
            "radicado": solicitud.radicado,
            "documento": solicitud.solicitante_numero_documento,
        })
        self.assertContains(resp_consulta, "El PDF está borroso.")

    def test_flujo_completo_arriendo_dadis_pago_y_certificado(self):
        solicitud = self._crear_solicitud_ciudadano()
        self.client.login(username="oficial_arriendo", password="Segura2026!")

        # Aprobar todos los soportes y asignar elemento sepulcral
        for sop in solicitud.soportes.all():
            self.client.post(reverse("arriendo:funcionario_detalle", args=[solicitud.pk]), {
                "accion": "soporte",
                "soporte_id": sop.pk,
                "estado_soporte": "APROBADO",
            })
        self.client.post(reverse("arriendo:funcionario_detalle", args=[solicitud.pk]), {
            "accion": "elemento",
            "tipo_elemento": "BOVEDA",
            "cementerio": "MANGA",
            "sector": "Sector Central",
            "numero_elemento": "B-205",
        })
        self.client.post(reverse("arriendo:funcionario_detalle", args=[solicitud.pk]), {"accion": "aprobar"})
        solicitud.refresh_from_db()
        self.assertEqual(solicitud.estado, SolicitudArriendo.Estado.PENDIENTE_DADIS)
        self.assertIsNotNone(solicitud.solicitud_dadis)

        # Funcionario DADIS aprueba los soportes y expide licencia de inhumación
        dadis = solicitud.solicitud_dadis
        for sop_dadis in dadis.soportes.all():
            self.client.post(reverse("funcionario_detalle", args=[dadis.pk]), {
                "accion": "soporte",
                "soporte_id": sop_dadis.pk,
                "verificado": "1",
            })
        self.client.post(reverse("funcionario_detalle", args=[dadis.pk]), {"accion": "expedir"})
        solicitud.refresh_from_db()
        self.assertEqual(solicitud.estado, SolicitudArriendo.Estado.APROBADA_DADIS)

        # Funcionario de arriendo envía enlace de pago
        self.client.post(reverse("arriendo:funcionario_detalle", args=[solicitud.pk]), {"accion": "enviar_pago"})
        solicitud.refresh_from_db()
        self.assertEqual(solicitud.estado, SolicitudArriendo.Estado.PENDIENTE_PAGO)

        # Ciudadano ve el link de pago en consulta y simula el pago
        resp_consulta = self.client.post(reverse("arriendo:consulta"), {
            "radicado": solicitud.radicado,
            "documento": solicitud.solicitante_numero_documento,
        })
        self.assertContains(resp_consulta, reverse("arriendo:pago_simulado", args=[solicitud.uuid]))

        self.client.post(reverse("arriendo:pago_simulado", args=[solicitud.uuid]), {"metodo_pago": "PSE"})
        solicitud.refresh_from_db()
        self.assertEqual(solicitud.estado, SolicitudArriendo.Estado.PAGADA)
        self.assertTrue(solicitud.numero_certificado_pago.startswith("CAR-"))

        # Descarga de certificado PDF tanto por ciudadano como por funcionario
        pdf_ciudadano = self.client.get(reverse("arriendo:certificado_ciudadano", args=[solicitud.uuid]))
        self.assertEqual(pdf_ciudadano.status_code, 200)
        self.assertEqual(pdf_ciudadano["Content-Type"], "application/pdf")

        pdf_func = self.client.get(reverse("arriendo:certificado_funcionario", args=[solicitud.pk]))
        self.assertEqual(pdf_func.status_code, 200)
        self.assertEqual(pdf_func["Content-Type"], "application/pdf")

    def test_rechazo_dadis_rechaza_arriendo(self):
        solicitud = self._crear_solicitud_ciudadano()
        self.client.login(username="oficial_arriendo", password="Segura2026!")

        for sop in solicitud.soportes.all():
            self.client.post(reverse("arriendo:funcionario_detalle", args=[solicitud.pk]), {
                "accion": "soporte",
                "soporte_id": sop.pk,
                "estado_soporte": "APROBADO",
            })
        self.client.post(reverse("arriendo:funcionario_detalle", args=[solicitud.pk]), {
            "accion": "elemento",
            "tipo_elemento": "PROFUNDIZACION",
            "cementerio": "TERNERA",
            "sector": "Sector Sur",
            "numero_elemento": "P-14",
        })
        self.client.post(reverse("arriendo:funcionario_detalle", args=[solicitud.pk]), {"accion": "aprobar"})
        solicitud.refresh_from_db()

        self.client.post(reverse("funcionario_detalle", args=[solicitud.solicitud_dadis.pk]), {
            "accion": "rechazar",
            "observaciones": "Acta de defunción no válida en DADIS.",
        })
        solicitud.refresh_from_db()
        self.assertEqual(solicitud.estado, SolicitudArriendo.Estado.RECHAZADA)
        self.assertIn("Acta de defunción no válida en DADIS", solicitud.motivo_rechazo)
