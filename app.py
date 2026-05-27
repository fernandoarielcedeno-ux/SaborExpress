import sys
from pathlib import Path
import streamlit as st

sys.path.append(str(Path(__file__).resolve().parent))
import config
from database import db


@st.cache_resource
def _preparar_base():
    db.setup()
    return True


_preparar_base()

st.set_page_config(
    page_title=config.BUSINESS_NAME,
    page_icon=None,
    layout="centered",
)


css_path = config.ASSETS_DIR / "styles.css"
if css_path.exists():
    st.markdown(f"<style>{css_path.read_text()}</style>", unsafe_allow_html=True)


logo_path = config.ASSETS_DIR / "logo.svg"
if logo_path.exists():
    st.logo(str(logo_path), size="large")


if logo_path.exists():
    col_logo = st.columns([1, 2, 1])[1]
    col_logo.image(str(logo_path), use_container_width=True)

st.markdown(
    "<div class='hero-tagline'>Sistema inteligente de pedidos</div>",
    unsafe_allow_html=True,
)

st.markdown("<div class='divider-accent'></div>", unsafe_allow_html=True)


c1, c2 = st.columns(2)

with c1:
    st.markdown("""
    <div class='modulo-card'>
        <h4>Chat Cliente</h4>
        <p>El cliente pide, revisa su carrito y paga en un chat conversacional.</p>
    </div>
    """, unsafe_allow_html=True)
    st.page_link("pages/1_Chat_Cliente.py", label="Ir al chat")

    st.markdown("""
    <div class='modulo-card' style='margin-top:8px'>
        <h4>Administracion</h4>
        <p>Editar el menu, disponibilidad de productos y generar codigos QR por mesa.</p>
    </div>
    """, unsafe_allow_html=True)
    st.page_link("pages/3_Admin.py", label="Ir al admin")

with c2:
    st.markdown("""
    <div class='modulo-card'>
        <h4>Cocina</h4>
        <p>Tablero en tiempo real con todos los pedidos activos y sus estados.</p>
    </div>
    """, unsafe_allow_html=True)
    st.page_link("pages/2_Cocina.py", label="Ir a cocina")

    st.markdown("""
    <div class='modulo-card' style='margin-top:8px'>
        <h4>Reportes</h4>
        <p>Ventas del dia, ticket promedio, tendencia semanal y productos top.</p>
    </div>
    """, unsafe_allow_html=True)
    st.page_link("pages/4_Reportes.py", label="Ir a reportes")

st.markdown("<div class='divider-accent'></div>", unsafe_allow_html=True)

st.info(
    f"Proveedor de pagos: **{config.PAYMENT_PROVIDER}**  —  "
    "Los pagos se aprueban en modo simulado hasta configurar una cuenta real."
)
