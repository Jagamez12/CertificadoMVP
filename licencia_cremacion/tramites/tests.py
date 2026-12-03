from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from .models import LicenciaTipo, Solicitud, Soporte

PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\n%%EOF"


def archivo(nombre="soporte.pdf"):
    return SimpleUploadedFile(nombre, PDF, content_type="application/pdf")


class FlujoCiudadanoTests(TestCase):
    def iniciar(self):
        response = self.client.post(reverse("tramite"))
        self.assertRedirects(response, reverse("tramite_paso", args=[2]))

    def datos_basicos(self, licencias=None, extras_licencias=None, **fallecido):
        self.client.post(reverse("tramite_paso", args=[2]), {
            "solicitante_nombre": "Ciudadano Demo",
            "solicitante_tipo_documento": "CC",
            "solicitante_numero_documento": "123456789",
            "celular": "3001234567",
            "correo": "demo@example.com",
        })
        self.client.post(reverse("tramite_paso", args=[3]), {"metodo_validacion": "CORREO"})
        self.client.post(reverse("tramite_paso", args=[4]), {"codigo": "112233"})
        datos = {
            "fallecido_tipo_documento": "CC",
            "fallecido_numero_documento": "987654",
            "fallecido_nombre": "Persona Fallecida",
            "fallecido_sexo": "MASCULINO",
            "fecha_nacimiento": "1950-05-10",
            "parentesco": "Padre",
            "tipo_fallecimiento": "NATURAL",
            "fecha_defuncion": "2026-10-20",
            "acta_defuncion": "ACTA-001",
            "es_trasladado_fuera": "False",
            "parque_cementerial": "Jardines de Cartagena",
        }
        datos.update(fallecido)
        self.client.post(reverse("tramite_paso", args=[5]), datos)

        datos_paso_6 = {"licencias": licencias or ["CREMACION"]}
        if extras_licencias:
            datos_paso_6.update(extras_licencias)
        self.client.post(reverse("tramite_paso", args=[6]), datos_paso_6)

    def soportes_base(self):
        return {
            "ACTA": archivo("acta.pdf"),
            "ID_SOLICITANTE": archivo("solicitante.pdf"),
            "ID_FALLECIDO": archivo("fallecido.pdf"),
        }

    def test_flujo_completo_genera_radicado(self):
        self.iniciar()
        self.datos_basicos(licencias=["INHUMACION"], extras_licencias={"inhumacion_parque_cementerial": "Jardines"})
        response = self.client.post(reverse("tramite_paso", args=[7]), self.soportes_base())
        self.assertRedirects(response, reverse("tramite_paso", args=[8]))
        response = self.client.post(reverse("tramite_paso", args=[8]), {"acepta_tratamiento": "on", "declara_veracidad": "on"})
        self.assertEqual(response.status_code, 302)
        solicitud = Solicitud.objects.get()
        self.assertEqual(solicitud.estado, "RADICADA")
        self.assertTrue(solicitud.radicado.startswith("LC-"))
        self.assertEqual(solicitud.soportes.count(), 3)

    def test_solicitud_multiple_exhumacion_cremacion_traslado_cenizas(self):
        self.iniciar()
        self.datos_basicos(
            licencias=["EXHUMACION", "CREMACION", "TRASLADO_CENIZAS"],
            extras_licencias={
                "exhumacion_sector": "Norte",
                "exhumacion_boveda": "B-12",
                "exhumacion_bloque": "Bloque 4",
                "traslado_cenizas_cementerio_cremacion": "Crematorio Distrital",
                "traslado_cenizas_fecha_inhumacion": "2020-01-15",
            },
        )
        solicitud = Solicitud.objects.get()
        self.assertEqual(set(solicitud.codigos_licencias), {"EXHUMACION", "CREMACION", "TRASLADO_CENIZAS"})
        self.assertEqual(solicitud.datos_exhumacion.boveda, "B-12")
        self.assertEqual(solicitud.datos_traslado_cenizas.cementerio_cremacion, "Crematorio Distrital")
        soportes = {"ACTA": archivo("acta.pdf"), "ID_SOLICITANTE": archivo("sol.pdf")}
        response = self.client.post(reverse("tramite_paso", args=[7]), soportes)
        self.assertRedirects(response, reverse("tramite_paso", args=[8]))

    def test_traslado_restos_distrital_exige_titulo_propiedad(self):
        self.iniciar()
        self.datos_basicos(
            licencias=["TRASLADO_RESTOS"],
            extras_licencias={
                "traslado_restos_fecha_inhumacion": "2019-06-10",
                "traslado_restos_cementerio_origen": "Manga",
                "traslado_restos_tipo_destino": "DISTRITAL",
                "traslado_restos_cementerio_destino": "Albornoz",
            },
        )
        solicitud = Solicitud.objects.get()
        self.assertIn("TITULO_PROPIEDAD", solicitud.soportes_requeridos)

    def test_inhumacion_fuera_cartagena_exige_licencia_traslado(self):
        self.iniciar()
        self.datos_basicos(
            licencias=["INHUMACION"],
            extras_licencias={"inhumacion_parque_cementerial": "Cementerio Central"},
            es_trasladado_fuera="True",
        )
        solicitud = Solicitud.objects.get()
        self.assertIn("LICENCIA_TRASLADO", solicitud.soportes_requeridos)

    def test_rechaza_codigo_incorrecto(self):
        self.iniciar()
        self.client.post(reverse("tramite_paso", args=[2]), {"solicitante_nombre": "Demo", "solicitante_tipo_documento": "CC", "solicitante_numero_documento": "123456", "celular": "3001234567", "correo": "demo@example.com"})
        self.client.post(reverse("tramite_paso", args=[3]), {"metodo_validacion": "WHATSAPP"})
        response = self.client.post(reverse("tramite_paso", args=[4]), {"codigo": "000000"})
        self.assertContains(response, "El código no es correcto")
        self.assertFalse(Solicitud.objects.get().identidad_verificada)

    def test_muerte_no_natural_exige_fiscalia(self):
        self.iniciar()
        self.datos_basicos(licencias=["CREMACION"], tipo_fallecimiento="NO_NATURAL")
        solicitud = Solicitud.objects.get()
        self.assertIn("FISCALIA", solicitud.soportes_requeridos)
        response = self.client.post(reverse("tramite_paso", args=[7]), {"ACTA": archivo("acta.pdf"), "ID_SOLICITANTE": archivo("sol.pdf")})
        self.assertContains(response, "Carga todos los soportes obligatorios")


class FuncionarioTests(TestCase):
    def setUp(self):
        LicenciaTipo.asegurar_catalogo()
        self.user = get_user_model().objects.create_user("oficial", password="Segura2026!", is_staff=True)
        self.solicitud = Solicitud.objects.create(
            radicado="LC-2026-000100", estado="RADICADA", solicitante_nombre="Ciudadano Demo",
            solicitante_tipo_documento="CC", solicitante_numero_documento="123456789", celular="3001234567",
            correo="demo@example.com", metodo_validacion="CORREO", identidad_verificada=True,
            fallecido_tipo_documento="CC", fallecido_numero_documento="998877", fallecido_nombre="Persona Demo",
            parentesco="Madre", tipo_fallecimiento="NATURAL", fecha_defuncion="2026-10-20", acta_defuncion="A-1",
            acepta_tratamiento=True, declara_veracidad=True,
        )
        self.solicitud.licencias.set(LicenciaTipo.objects.filter(codigo__in=["EXHUMACION", "CREMACION"]))
        for tipo in self.solicitud.soportes_requeridos:
            Soporte.objects.create(solicitud=self.solicitud, tipo=tipo, archivo=archivo(), nombre_original="doc.pdf")

    def test_panel_requiere_funcionario(self):
        response = self.client.get(reverse("funcionario_dashboard"))
        self.assertEqual(response.status_code, 302)
        self.client.login(username="oficial", password="Segura2026!")
        response = self.client.get(reverse("funcionario_dashboard"))
        self.assertContains(response, self.solicitud.radicado)

    def test_no_expide_sin_verificar_soportes(self):
        self.client.login(username="oficial", password="Segura2026!")
        self.client.post(reverse("funcionario_detalle", args=[self.solicitud.pk]), {"accion": "expedir"})
        self.solicitud.refresh_from_db()
        self.assertEqual(self.solicitud.estado, "RADICADA")

    def test_expide_y_descarga_certificados_individuales_y_consolidado(self):
        self.client.login(username="oficial", password="Segura2026!")
        for soporte in self.solicitud.soportes.all():
            self.client.post(reverse("funcionario_detalle", args=[self.solicitud.pk]), {"accion": "soporte", "soporte_id": soporte.pk, "verificado": "1"})
        self.client.post(reverse("funcionario_detalle", args=[self.solicitud.pk]), {"accion": "expedir"})
        self.solicitud.refresh_from_db()
        self.assertEqual(self.solicitud.estado, "EXPEDIDA")
        self.assertTrue(self.solicitud.numero_certificado.startswith("CLC-"))
        response = self.client.get(reverse("certificado_funcionario", args=[self.solicitud.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        response_exh = self.client.get(reverse("certificado_funcionario_tipo", args=[self.solicitud.pk, "EXHUMACION"]))
        self.assertEqual(response_exh.status_code, 200)
        self.assertEqual(response_exh["Content-Type"], "application/pdf")

    def test_rechazar_solicitud(self):
        self.client.login(username="oficial", password="Segura2026!")
        self.client.post(
            reverse("funcionario_detalle", args=[self.solicitud.pk]),
            {"accion": "rechazar", "observaciones": "Documento ilegible o inconsistente."},
        )
        self.solicitud.refresh_from_db()
        self.assertEqual(self.solicitud.estado, "RECHAZADA")
