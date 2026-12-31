import base64
from io import BytesIO
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

TINTA = colors.HexColor("#17243a")
MUTED = colors.HexColor("#526176")


def generar_acta_solemnidad(solicitud):
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=24 * mm,
        leftMargin=24 * mm,
        topMargin=20 * mm,
        bottomMargin=18 * mm,
        title=f"Acta de Entrega Solemnidad {solicitud.numero_acta or solicitud.radicado}",
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Centro", parent=styles["Normal"], alignment=TA_CENTER, fontName="Helvetica", fontSize=10, leading=15, textColor=MUTED))
    styles.add(ParagraphStyle(name="TituloActa", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=17, leading=22, textColor=TINTA, spaceAfter=10))
    styles.add(ParagraphStyle(name="CuerpoActa", parent=styles["BodyText"], fontName="Helvetica", fontSize=10.5, leading=17, textColor=TINTA, alignment=TA_LEFT))

    implementos = []
    if solicitud.incluye_ataud:
        implementos.append("Ataúd")
    if solicitud.incluye_feretro:
        implementos.append("Féretro")
    if solicitud.incluye_flores:
        implementos.append("Arreglo floral (flores)")

    story = [
        Paragraph("ALCALDÍA DISTRITAL DE CARTAGENA · SERVICIO DE SOLEMNIDAD", styles["Centro"]),
        Spacer(1, 10 * mm),
        Paragraph("ACTA DE ENTREGA DE IMPLEMENTOS<br/>SERVICIO DE SOLEMNIDAD", styles["TituloActa"]),
        Paragraph(f"Acta N.° {solicitud.numero_acta or 'PENDIENTE'} · Radicado {solicitud.radicado}", styles["Centro"]),
        Spacer(1, 8 * mm),
        Paragraph(
            "La Alcaldía Distrital de Cartagena, a través de la funeraria autorizada, hace entrega al solicitante/responsable de los implementos correspondientes al Servicio de Solemnidad para cristiana sepultura (este servicio no incluye bóveda ni lote para sepultar):",
            styles["CuerpoActa"],
        ),
        Spacer(1, 6 * mm),
    ]

    datos = [
        ["Condición acreditada", solicitud.get_condicion_solemnidad_display()],
        ["Fallecido", f"{solicitud.fallecido_nombre} ({solicitud.fallecido_tipo_documento} {solicitud.fallecido_numero_documento})"],
        ["Solicitante / Responsable", f"{solicitud.solicitante_nombre} ({solicitud.solicitante_tipo_documento} {solicitud.solicitante_numero_documento})"],
        ["Implementos entregados", ", ".join(implementos) or "Según detalle"],
        ["Observación", solicitud.detalle_implementos or "No incluye bóveda ni lote para sepultar."],
    ]
    if solicitud.funeraria_usuario:
        datos.append(["Funeraria responsable", solicitud.funeraria_usuario.get_full_name() or solicitud.funeraria_usuario.username])

    tabla = Table(datos, colWidths=[54 * mm, 103 * mm])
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

    story.append(tabla)
    story.append(Spacer(1, 10 * mm))

    if solicitud.firmado_en:
        fecha_firma = timezone.localtime(solicitud.firmado_en).strftime("%d/%m/%Y %H:%M")
        story.append(Paragraph(f"<b>Firma digital del solicitante:</b> {solicitud.firma_nombre} ({fecha_firma})", styles["CuerpoActa"]))
        if solicitud.firma_data_url and solicitud.firma_data_url.startswith("data:image/png;base64,"):
            try:
                raw_b64 = solicitud.firma_data_url.split(",", 1)[1]
                img_bytes = BytesIO(base64.b64decode(raw_b64))
                story.append(Spacer(1, 3 * mm))
                story.append(Image(img_bytes, width=60 * mm, height=24 * mm))
            except Exception:
                pass
    else:
        story.append(Paragraph("<i>Documento pendiente de firma digital por parte del solicitante.</i>", styles["CuerpoActa"]))

    story.extend([
        Spacer(1, 12 * mm),
        Paragraph("Documento electrónico del Servicio de Solemnidad (MVP)", styles["Centro"]),
        Paragraph(f"Identificador de verificación: {solicitud.uuid}", styles["Centro"]),
    ])

    doc.build(story)
    buffer.seek(0)
    return buffer
