import sys
from pathlib import Path
from io import BytesIO
import datetime

import streamlit as st
import plotly.graph_objects as go

sys.path.append(str(Path(__file__).resolve().parent.parent))
import config
from database import db
from core import models

db.setup()

st.set_page_config(
    page_title=f"Reportes · {config.BUSINESS_NAME}",
    page_icon=None,
    layout="wide",
)

css_path = config.ASSETS_DIR / "styles.css"
if css_path.exists():
    st.markdown(f"<style>{css_path.read_text()}</style>", unsafe_allow_html=True)

logo_path = config.ASSETS_DIR / "logo.svg"
if logo_path.exists():
    st.logo(str(logo_path), size="large")

CLAVE = "saborexpress"
if "reportes_ok" not in st.session_state:
    st.session_state.reportes_ok = False

if not st.session_state.reportes_ok:
    col = st.columns([1, 2, 1])[1]
    with col:
        if logo_path.exists():
            st.image(str(logo_path), use_container_width=True)
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown(
            "<p style='text-align:center;color:#888;'>Acceso restringido. Ingresa tu contraseña.</p>",
            unsafe_allow_html=True,
        )
        clave = st.text_input("Contraseña", type="password", placeholder="••••••••••")
        if st.button("Acceder", use_container_width=True, type="primary"):
            if clave == CLAVE:
                st.session_state.reportes_ok = True
                st.rerun()
            else:
                st.error("Contraseña incorrecta.")
    st.stop()


s = config.CURRENCY_SYMBOL
hoy = models.sales_summary()
serie = models.sales_by_day(7)
top = models.top_products(5)


def generar_pdf_reporte() -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
    )
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )

    NARANJA      = colors.HexColor("#FF7A18")
    ROJO         = colors.HexColor("#FF4D2D")
    FONDO_OSCURO = colors.HexColor("#1C1C1C")
    GRIS_TEXTO   = colors.HexColor("#555555")
    BLANCO       = colors.white
    GRIS_CLARO   = colors.HexColor("#F5F5F5")
    GRIS_MEDIO   = colors.HexColor("#E0E0E0")

    styles = getSampleStyleSheet()

    estilo_titulo = ParagraphStyle(
        "titulo",
        parent=styles["Normal"],
        fontSize=22,
        leading=26,
        textColor=FONDO_OSCURO,
        fontName="Helvetica-Bold",
        spaceAfter=2,
    )
    estilo_subtitulo = ParagraphStyle(
        "subtitulo",
        parent=styles["Normal"],
        fontSize=11,
        textColor=GRIS_TEXTO,
        fontName="Helvetica",
        spaceAfter=4,
    )
    estilo_seccion = ParagraphStyle(
        "seccion",
        parent=styles["Normal"],
        fontSize=13,
        leading=16,
        textColor=FONDO_OSCURO,
        fontName="Helvetica-Bold",
        spaceBefore=14,
        spaceAfter=6,
    )
    estilo_nota = ParagraphStyle(
        "nota",
        parent=styles["Normal"],
        fontSize=8,
        textColor=GRIS_TEXTO,
        fontName="Helvetica-Oblique",
        spaceAfter=4,
    )

    ahora = datetime.datetime.now()
    fecha_str = ahora.strftime("%d de %B de %Y, %H:%M hrs")

    story = []


    story.append(Paragraph(f"📊 {config.BUSINESS_NAME}", estilo_titulo))
    story.append(Paragraph("Reporte de Ventas", estilo_titulo))
    story.append(Paragraph(f"Generado el {fecha_str}", estilo_subtitulo))
    story.append(HRFlowable(width="100%", thickness=2, color=NARANJA, spaceAfter=12))


    story.append(Paragraph("Resumen del día", estilo_seccion))

    metricas_data = [
        ["Métrica", "Valor"],
        ["  Ventas de hoy",        f"{s}{hoy['ventas']:.2f}"],
        ["  Pedidos de hoy",       str(hoy["pedidos"])],
        ["  Ticket promedio",       f"{s}{hoy['ticket_promedio']:.2f}"],
    ]
    t_metricas = Table(metricas_data, colWidths=[10 * cm, 6 * cm])
    t_metricas.setStyle(TableStyle([
        ("BACKGROUND",   (0, 0), (-1, 0),  FONDO_OSCURO),
        ("TEXTCOLOR",    (0, 0), (-1, 0),  BLANCO),
        ("FONTNAME",     (0, 0), (-1, 0),  "Helvetica-Bold"),
        ("FONTSIZE",     (0, 0), (-1, 0),  10),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [GRIS_CLARO, BLANCO]),
        ("FONTNAME",     (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE",     (0, 1), (-1, -1), 10),
        ("FONTNAME",     (1, 1), (1, -1),  "Helvetica-Bold"),
        ("TEXTCOLOR",    (1, 1), (1, -1),  ROJO),
        ("ALIGN",        (1, 0), (1, -1),  "RIGHT"),
        ("ALIGN",        (0, 0), (0, -1),  "LEFT"),
        ("LEFTPADDING",  (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING",   (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 7),
        ("GRID",         (0, 0), (-1, -1), 0.5, GRIS_MEDIO),
        ("ROUNDEDCORNERS", [4]),
    ]))
    story.append(t_metricas)


    story.append(Paragraph("Ventas — últimos 7 días", estilo_seccion))

    if serie:
        encabezado = [["Fecha", "Ventas"]]
        filas = [[f["dia"], f"{s}{f['ventas']:.2f}"] for f in serie]
        total_periodo = sum(f["ventas"] for f in serie)
        filas_tabla = encabezado + filas + [["TOTAL", f"{s}{total_periodo:.2f}"]]

        t_serie = Table(filas_tabla, colWidths=[10 * cm, 6 * cm])
        n = len(filas_tabla)
        t_serie.setStyle(TableStyle([
 
            ("BACKGROUND",    (0, 0), (-1, 0),   FONDO_OSCURO),
            ("TEXTCOLOR",     (0, 0), (-1, 0),   BLANCO),
            ("FONTNAME",      (0, 0), (-1, 0),   "Helvetica-Bold"),
            ("FONTSIZE",      (0, 0), (-1, 0),   10),

            ("ROWBACKGROUNDS",(0, 1), (-1, n - 2), [GRIS_CLARO, BLANCO]),
            ("FONTNAME",      (0, 1), (-1, n - 2), "Helvetica"),
            ("FONTSIZE",      (0, 1), (-1, n - 2), 10),
            ("TEXTCOLOR",     (1, 1), (1, n - 2),  ROJO),
            ("FONTNAME",      (1, 1), (1, n - 2),  "Helvetica-Bold"),

            ("BACKGROUND",    (0, n - 1), (-1, n - 1), NARANJA),
            ("TEXTCOLOR",     (0, n - 1), (-1, n - 1), BLANCO),
            ("FONTNAME",      (0, n - 1), (-1, n - 1), "Helvetica-Bold"),
            ("FONTSIZE",      (0, n - 1), (-1, n - 1), 10),

            ("ALIGN",         (1, 0), (1, -1),   "RIGHT"),
            ("ALIGN",         (0, 0), (0, -1),   "LEFT"),
            ("LEFTPADDING",   (0, 0), (-1, -1),  10),
            ("RIGHTPADDING",  (0, 0), (-1, -1),  10),
            ("TOPPADDING",    (0, 0), (-1, -1),  7),
            ("BOTTOMPADDING", (0, 0), (-1, -1),  7),
            ("GRID",          (0, 0), (-1, -1),  0.5, GRIS_MEDIO),
        ]))
        story.append(t_serie)
    else:
        story.append(Paragraph("Sin ventas registradas en este período.", estilo_nota))


    story.append(Paragraph("Top 5 productos más vendidos", estilo_seccion))

    if top:
        encabezado = [["#", "Producto", "Unidades", "Ingresos"]]
        filas = [
            [
                str(i + 1),
                f"{p['emoji']}  {p['name']}",
                str(p["unidades"]),
                f"{s}{p['ingresos']:.2f}",
            ]
            for i, p in enumerate(top)
        ]
        filas_tabla = encabezado + filas

        t_top = Table(filas_tabla, colWidths=[1.2 * cm, 8.8 * cm, 3 * cm, 3 * cm])
        n2 = len(filas_tabla)
        t_top.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, 0),   FONDO_OSCURO),
            ("TEXTCOLOR",     (0, 0), (-1, 0),   BLANCO),
            ("FONTNAME",      (0, 0), (-1, 0),   "Helvetica-Bold"),
            ("FONTSIZE",      (0, 0), (-1, 0),   10),
            ("ROWBACKGROUNDS",(0, 1), (-1, n2-1), [GRIS_CLARO, BLANCO]),
            ("FONTNAME",      (0, 1), (-1, n2-1), "Helvetica"),
            ("FONTSIZE",      (0, 1), (-1, n2-1), 10),
            ("FONTNAME",      (3, 1), (3, n2-1),  "Helvetica-Bold"),
            ("TEXTCOLOR",     (3, 1), (3, n2-1),  ROJO),
            ("ALIGN",         (0, 0), (0, -1),   "CENTER"),
            ("ALIGN",         (2, 0), (3, -1),   "RIGHT"),
            ("ALIGN",         (1, 0), (1, -1),   "LEFT"),
            ("LEFTPADDING",   (0, 0), (-1, -1),  8),
            ("RIGHTPADDING",  (0, 0), (-1, -1),  8),
            ("TOPPADDING",    (0, 0), (-1, -1),  7),
            ("BOTTOMPADDING", (0, 0), (-1, -1),  7),
            ("GRID",          (0, 0), (-1, -1),  0.5, GRIS_MEDIO),
        ]))
        story.append(t_top)
    else:
        story.append(Paragraph("Sin productos vendidos aún.", estilo_nota))


    story.append(Spacer(1, 1 * cm))
    story.append(HRFlowable(width="100%", thickness=1, color=GRIS_MEDIO, spaceAfter=8))
    story.append(
        Paragraph(
            f"{config.BUSINESS_NAME}  ·  {config.BUSINESS_PHONE}  ·  Reporte generado automáticamente",
            ParagraphStyle(
                "pie",
                parent=styles["Normal"],
                fontSize=8,
                textColor=GRIS_TEXTO,
                alignment=TA_CENTER,
                fontName="Helvetica-Oblique",
            ),
        )
    )

    doc.build(story)
    return buffer.getvalue()



col_titulo, col_boton = st.columns([3, 1], vertical_alignment="center")

with col_titulo:
    st.markdown(
        "<h2 style='color:#F0EDE8;font-weight:800;margin-bottom:4px;'>Reportes de ventas</h2>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "<div class='divider-accent' style='height:2px;background:linear-gradient(90deg,#FF7A18,#FF4D2D,transparent);margin-bottom:24px;'></div>",
        unsafe_allow_html=True,
    )

with col_boton:
    with st.spinner("Generando PDF…"):
        pdf_bytes = generar_pdf_reporte()
    nombre_archivo = f"reporte_{config.BUSINESS_NAME}_{datetime.date.today()}.pdf"
    st.download_button(
        label="⬇Descargar reporte PDF",
        data=pdf_bytes,
        file_name=nombre_archivo,
        mime="application/pdf",
        type="primary",
        use_container_width=True,
    )


c1, c2, c3 = st.columns(3)
c1.metric("Ventas de hoy",   f"{s}{hoy['ventas']:.2f}")
c2.metric("Pedidos de hoy",  hoy["pedidos"])
c3.metric("Ticket promedio", f"{s}{hoy['ticket_promedio']:.2f}")

st.markdown("<br>", unsafe_allow_html=True)


st.markdown(
    "<h4 style='color:#F0EDE8;font-weight:700;'>Ventas últimos 7 días</h4>",
    unsafe_allow_html=True,
)

if serie:
    dias   = [f["dia"]    for f in serie]
    ventas = [f["ventas"] for f in serie]
    fig = go.Figure(
        go.Bar(
            x=dias,
            y=ventas,
            marker=dict(
                color=ventas,
                colorscale=[[0, "#FF7A18"], [1, "#FF4D2D"]],
                showscale=False,
            ),
            text=[f"{s}{v:.0f}" for v in ventas],
            textposition="outside",
            textfont=dict(color="#F0EDE8", size=11),
        )
    )
    fig.update_layout(
        plot_bgcolor="#181818",
        paper_bgcolor="#181818",
        font=dict(color="#888", family="Inter, sans-serif"),
        xaxis=dict(gridcolor="#252525", linecolor="#333", tickfont=dict(color="#888")),
        yaxis=dict(gridcolor="#252525", linecolor="#333", tickfont=dict(color="#888"), tickprefix=s),
        margin=dict(l=20, r=20, t=20, b=20),
        height=320,
    )
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("Aún no hay ventas registradas.")

st.markdown("<br>", unsafe_allow_html=True)


st.markdown(
    "<h4 style='color:#F0EDE8;font-weight:700;'>Productos más vendidos</h4>",
    unsafe_allow_html=True,
)

if top:
    nombres  = [p["name"]     for p in top]
    unidades = [p["unidades"] for p in top]
    ingresos = [p["ingresos"] for p in top]

    fig2 = go.Figure()
    fig2.add_trace(go.Bar(
        name="Unidades",
        x=nombres,
        y=unidades,
        marker_color="#FF7A18",
        text=unidades,
        textposition="outside",
        textfont=dict(color="#F0EDE8", size=11),
    ))
    fig2.add_trace(go.Bar(
        name=f"Ingresos ({config.CURRENCY})",
        x=nombres,
        y=ingresos,
        marker_color="#FF4D2D",
        text=[f"{s}{v:.0f}" for v in ingresos],
        textposition="outside",
        textfont=dict(color="#F0EDE8", size=11),
        yaxis="y2",
    ))
    fig2.update_layout(
        barmode="group",
        plot_bgcolor="#181818",
        paper_bgcolor="#181818",
        font=dict(color="#888", family="Inter, sans-serif"),
        xaxis=dict(gridcolor="#252525", linecolor="#333", tickfont=dict(color="#888")),
        yaxis=dict(gridcolor="#252525", linecolor="#333", tickfont=dict(color="#888"), title="Unidades"),
        yaxis2=dict(overlaying="y", side="right", tickfont=dict(color="#888"), title="Ingresos", tickprefix=s),
        legend=dict(bgcolor="#1C1C1C", bordercolor="#333", borderwidth=1, font=dict(color="#888")),
        margin=dict(l=20, r=60, t=20, b=20),
        height=340,
    )
    st.plotly_chart(fig2, use_container_width=True)
else:
    st.info("Aún no hay productos vendidos.")

with st.sidebar:
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("Cerrar sesión", use_container_width=True):
        st.session_state.reportes_ok = False
        st.rerun()
