from io import BytesIO
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

TINTA = colors.HexColor("#17243a")
MUTED = colors.HexColor("#526176")


def generar_certificado_arriendo(arriendo):
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=24 * mm,
        leftMargin=24 * mm,
        topMargin=20 * mm,
        bottomMargin=18 * mm,
        title=f"Certificado de Arriendo {arriendo.numero_certificado_pago}",
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Centro", parent=styles["Normal"], alignment=TA_CENTER, fontName="Helvetica", fontSize=10, leading=15, textColor=MUTED))
    styles.add(ParagraphStyle(name="TituloCert", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=17, leading=22, textColor=TINTA, spaceAfter=10))
    styles.add(ParagraphStyle(name="CuerpoCert", parent=styles["BodyText"], fontName="Helvetica", fontSize=10.5, leading=17, textColor=TINTA, alignment=TA_LEFT))

    fecha_pago = (
        timezone.localtime(arriendo.pagado_en).strftime("%d/%m/%Y, %H:%M")
        if arriendo.pagado_en
        else timezone.localtime(timezone.now()).strftime("%d/%m/%Y, %H:%M")
    )

    story = [
        Paragraph("ALCALDÍA DISTRITAL DE CARTAGENA · ADMINISTRACIÓN DE CEMENTERIOS", styles["Centro"]),
        Spacer(1, 10 * mm),
        Paragraph("CERTIFICADO DE PAGO Y ARRIENDO DE<br/>ELEMENTO SEPULCRAL", styles["TituloCert"]),
        Paragraph(f"Certificado N.° {arriendo.numero_certificado_pago}", styles["Centro"]),
        Spacer(1, 8 * mm),
        Paragraph(
            "Se certifica que el solicitante realizó satisfactoriamente el pago correspondiente al arriendo del elemento sepulcral asignado, contando con la aprobación documental y la licencia de inhumación expedida por el DADIS:",
            styles["CuerpoCert"],
        ),
        Spacer(1, 6 * mm),
    ]

    datos = [
        ["Radicado de arriendo", arriendo.radicado],
        ["Referencia de pago", arriendo.referencia_pago or "N/A"],
        ["Valor pagado (MVP)", f"$ {arriendo.valor_pago:,} COP".replace(",", ".")],
        ["Medio de pago", arriendo.metodo_pago_simulado or "Simulación"],
        ["Fecha y hora de pago", fecha_pago],
        ["Solicitante", f"{arriendo.solicitante_nombre} ({arriendo.solicitante_tipo_documento} {arriendo.solicitante_numero_documento})"],
        ["Fallecido", f"{arriendo.fallecido_nombre} ({arriendo.fallecido_tipo_documento} {arriendo.fallecido_numero_documento})"],
        ["Tipo de elemento sepulcral", arriendo.get_tipo_elemento_display()],
        ["Cementerio de destino", arriendo.get_cementerio_display()],
        ["Sector", arriendo.sector],
        ["Número de elemento / bóveda", arriendo.numero_elemento],
    ]
    if arriendo.solicitud_dadis:
        datos.append(["Radicado DADIS (Inhumación)", arriendo.solicitud_dadis.radicado])
        if arriendo.solicitud_dadis.numero_certificado:
            datos.append(["Licencia DADIS N.°", arriendo.solicitud_dadis.numero_certificado])

    tabla = Table(datos, colWidths=[58 * mm, 99 * mm])
    tabla.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("TEXTCOLOR", (0, 0), (0, -1), MUTED),
        ("TEXTCOLOR", (1, 0), (1, -1), TINTA),
        ("LINEBELOW", (0, 0), (-1, -2), 0.4, colors.HexColor("#dce3ed")),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))

    story.extend([
        tabla,
        Spacer(1, 12 * mm),
        Paragraph("Documento de certificación generado automáticamente tras la confirmación de pago (MVP).", styles["Centro"]),
        Paragraph(f"Identificador de verificación: {arriendo.uuid}", styles["Centro"]),
    ])

    doc.build(story)
    buffer.seek(0)
    return buffer
