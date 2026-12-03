from io import BytesIO
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from .models import LicenciaTipo

AZUL = colors.HexColor("#0756c9")
TINTA = colors.HexColor("#17243a")
MUTED = colors.HexColor("#526176")

TITULOS_LICENCIA = {
    LicenciaTipo.Codigo.INHUMACION: "CERTIFICADO DE LICENCIA DE<br/>INHUMACIÓN",
    LicenciaTipo.Codigo.EXHUMACION: "CERTIFICADO DE LICENCIA DE<br/>EXHUMACIÓN",
    LicenciaTipo.Codigo.CREMACION: "CERTIFICADO DE LICENCIA DE<br/>CREMACIÓN DE RESTOS",
    LicenciaTipo.Codigo.TRASLADO_RESTOS: "CERTIFICADO DE LICENCIA DE<br/>TRASLADO DE RESTOS",
    LicenciaTipo.Codigo.TRASLADO_CENIZAS: "CERTIFICADO DE LICENCIA DE<br/>TRASLADO DE CENIZAS",
}

DESCRIPCIONES_LICENCIA = {
    LicenciaTipo.Codigo.INHUMACION: "se expide la presente licencia de inhumación para sepultar el cuerpo de:",
    LicenciaTipo.Codigo.EXHUMACION: "se expide la presente licencia de exhumación de restos de:",
    LicenciaTipo.Codigo.CREMACION: "se expide la presente licencia de cremación de restos de:",
    LicenciaTipo.Codigo.TRASLADO_RESTOS: "se expide la presente licencia de traslado de restos de:",
    LicenciaTipo.Codigo.TRASLADO_CENIZAS: "se expide la presente licencia de traslado de cenizas de:",
}


def _bloque_licencia(solicitud, codigo, styles):
    titulo = TITULOS_LICENCIA.get(codigo, "CERTIFICADO DE LICENCIA")
    descripcion = DESCRIPCIONES_LICENCIA.get(codigo, "se expide la presente licencia a favor de:")
    story = [
        Paragraph("ALCALDÍA DISTRITAL DE CARTAGENA · DADIS", styles["Centro"]),
        Spacer(1, 10 * mm),
        Paragraph(titulo, styles["TituloCertificado"]),
        Paragraph(f"Certificado N.° {solicitud.numero_certificado} · ({codigo})", styles["Centro"]),
        Spacer(1, 8 * mm),
        Paragraph(
            f"El Departamento Administrativo Distrital de Salud (DADIS) certifica que, revisados los soportes aportados y cumplidos los requisitos del trámite, {descripcion}",
            styles["CuerpoCertificado"],
        ),
        Spacer(1, 6 * mm),
    ]

    datos = [
        ["Nombre del fallecido", solicitud.fallecido_nombre],
        ["Documento", f"{solicitud.fallecido_tipo_documento} {solicitud.fallecido_numero_documento}"],
    ]
    if solicitud.fallecido_sexo:
        datos.append(["Sexo", solicitud.get_fallecido_sexo_display()])
    if solicitud.fecha_nacimiento:
        datos.append(["Fecha de nacimiento", solicitud.fecha_nacimiento.strftime("%d/%m/%Y")])
    if solicitud.fecha_defuncion:
        datos.append(["Fecha de fallecimiento", solicitud.fecha_defuncion.strftime("%d/%m/%Y")])
    if solicitud.acta_defuncion:
        datos.append(["Certificado / Acta de defunción", solicitud.acta_defuncion])
    if solicitud.tipo_fallecimiento:
        datos.append(["Tipo de muerte", solicitud.get_tipo_fallecimiento_display()])
    datos.append(["¿Trasladado fuera de Cartagena?", "Sí" if solicitud.es_trasladado_fuera else "No"])
    if solicitud.parque_cementerial:
        datos.append(["Parque cementerial", solicitud.parque_cementerial])

    if codigo == LicenciaTipo.Codigo.EXHUMACION and hasattr(solicitud, "datos_exhumacion"):
        exh = solicitud.datos_exhumacion
        datos.extend([
            ["Sector de la bóveda", exh.sector],
            ["Bóveda", exh.boveda],
            ["Bloque", exh.bloque],
        ])
    elif codigo == LicenciaTipo.Codigo.TRASLADO_RESTOS and hasattr(solicitud, "datos_traslado_restos"):
        tr = solicitud.datos_traslado_restos
        datos.extend([
            ["Fecha de inhumación", tr.fecha_inhumacion.strftime("%d/%m/%Y")],
            ["Cementerio de origen", tr.cementerio_origen],
            ["Tipo de cementerio destino", tr.get_tipo_cementerio_destino_display()],
            ["Cementerio de destino", tr.cementerio_destino],
        ])
    elif codigo == LicenciaTipo.Codigo.TRASLADO_CENIZAS and hasattr(solicitud, "datos_traslado_cenizas"):
        tc = solicitud.datos_traslado_cenizas
        datos.extend([
            ["Cementerio de cremación", tc.cementerio_cremacion],
            ["Fecha de inhumación", tc.fecha_inhumacion.strftime("%d/%m/%Y")],
        ])

    datos.extend([
        ["Solicitante", f"{solicitud.solicitante_nombre} ({solicitud.solicitante_tipo_documento} {solicitud.solicitante_numero_documento})"],
        ["Parentesco", solicitud.parentesco],
        ["Radicado", solicitud.radicado],
    ])

    tabla = Table(datos, colWidths=[56 * mm, 101 * mm])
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

    expedidor = (
        solicitud.expedida_por.get_full_name() or solicitud.expedida_por.username
        if solicitud.expedida_por
        else "Funcionario DADIS"
    )
    fecha_exp = (
        timezone.localtime(solicitud.expedida_en).strftime("%d/%m/%Y, %H:%M")
        if solicitud.expedida_en
        else timezone.localtime(timezone.now()).strftime("%d/%m/%Y, %H:%M")
    )

    story.extend([
        tabla,
        Spacer(1, 10 * mm),
        Paragraph(f"Expedido el {fecha_exp} por {expedidor}.", styles["CuerpoCertificado"]),
        Spacer(1, 12 * mm),
        Paragraph("Documento de ejemplo generado electrónicamente (MVP) · Trámite gratuito", styles["Centro"]),
        Paragraph(f"Identificador de verificación: {solicitud.uuid}", styles["Centro"]),
    ])
    return story


def generar_certificado(solicitud, codigo_licencia=None):
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=24 * mm,
        leftMargin=24 * mm,
        topMargin=20 * mm,
        bottomMargin=18 * mm,
        title=f"Certificado {solicitud.numero_certificado}",
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Centro", parent=styles["Normal"], alignment=TA_CENTER, fontName="Helvetica", fontSize=10, leading=15, textColor=MUTED))
    styles.add(ParagraphStyle(name="TituloCertificado", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=18, leading=23, textColor=TINTA, spaceAfter=10))
    styles.add(ParagraphStyle(name="CuerpoCertificado", parent=styles["BodyText"], fontName="Helvetica", fontSize=10.5, leading=17, textColor=TINTA, alignment=TA_LEFT))

    if codigo_licencia:
        codigos = [codigo_licencia]
    else:
        codigos = solicitud.codigos_licencias or [LicenciaTipo.Codigo.CREMACION]

    story = []
    for idx, codigo in enumerate(codigos):
        if idx > 0:
            story.append(PageBreak())
        story.extend(_bloque_licencia(solicitud, codigo, styles))

    doc.build(story)
    buffer.seek(0)
    return buffer
