import sys
from pathlib import Path
import streamlit as st

sys.path.append(str(Path(__file__).resolve().parent.parent))
import config
from database import db
from core import models, qr_generator

db.setup()

st.set_page_config(
    page_title=f"Admin · {config.BUSINESS_NAME}",
    page_icon=None,
    layout="centered",
)

# ── CSS ──────────────────────────────────────────────────────────
css_path = config.ASSETS_DIR / "styles.css"
if css_path.exists():
    st.markdown(f"<style>{css_path.read_text()}</style>", unsafe_allow_html=True)

# ── Logo ─────────────────────────────────────────────────────────
logo_path = config.ASSETS_DIR / "logo.svg"
if logo_path.exists():
    st.logo(str(logo_path), size="large")
    col = st.columns([1, 2, 1])[1]
    col.image(str(logo_path), use_container_width=True)

st.markdown(
    "<h2 style='text-align:center;color:#F0EDE8;font-weight:800;margin-top:8px;'>Administracion</h2>",
    unsafe_allow_html=True,
)
st.markdown(
    "<div class='divider-accent' style='height:2px;background:linear-gradient(90deg,#FF7A18,#FF4D2D,transparent);margin-bottom:24px;'></div>",
    unsafe_allow_html=True,
)

# ── Autenticacion ─────────────────────────────────────────────────
CLAVE = "saborexpress"
if "admin_ok" not in st.session_state:
    st.session_state.admin_ok = False

if not st.session_state.admin_ok:
    st.markdown(
        "<p style='text-align:center;color:#888;margin-bottom:16px;'>Acceso restringido. Ingresa tu contrasena.</p>",
        unsafe_allow_html=True,
    )
    col_form = st.columns([1, 2, 1])[1]
    with col_form:
        clave = st.text_input("Contrasena", type="password", placeholder="••••••••••")
        if st.button("Acceder", use_container_width=True, type="primary"):
            if clave == CLAVE:
                st.session_state.admin_ok = True
                st.rerun()
            else:
                st.error("Contrasena incorrecta.")
    st.stop()

# ── Tabs ──────────────────────────────────────────────────────────
tab_menu, tab_qr = st.tabs(["Menu de productos", "Codigos QR"])

# ── Tab Menu ──────────────────────────────────────────────────────
with tab_menu:
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(
        "<h4 style='color:#F0EDE8;font-weight:700;'>Productos actuales</h4>",
        unsafe_allow_html=True,
    )

    for bloque in models.get_menu():
        st.markdown(
            f"<p style='color:#FF7A18;font-weight:600;font-size:0.8rem;"
            f"letter-spacing:2px;text-transform:uppercase;margin-bottom:6px;'>"
            f"{bloque['category']}</p>",
            unsafe_allow_html=True,
        )
        for item in bloque["items"]:
            c1, c2 = st.columns([5, 1])
            c1.write(f"{item['name']}  —  {config.CURRENCY_SYMBOL}{item['price']:.2f}")
            if c2.button("Agotar", key=f"ago_{item['id']}"):
                models.set_availability(item["id"], False)
                st.rerun()
        st.markdown("<hr style='border-color:#222;margin:10px 0;'>", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(
        "<h4 style='color:#F0EDE8;font-weight:700;'>Agregar producto</h4>",
        unsafe_allow_html=True,
    )

    cat_dict = {c["name"]: c["id"] for c in models.get_categories()}
    with st.form("nuevo_producto", clear_on_submit=True):
        nombre      = st.text_input("Nombre del producto")
        cat_nombre  = st.selectbox("Categoria", list(cat_dict.keys()))
        precio      = st.number_input("Precio (MXN)", min_value=1.0, step=1.0)
        descripcion = st.text_input("Descripcion", value="")
        enviado     = st.form_submit_button("Agregar producto", use_container_width=True, type="primary")
        if enviado and nombre:
            models.add_product(cat_dict[cat_nombre], nombre, descripcion, precio, emoji="")
            st.success(f"Producto «{nombre}» agregado correctamente.")
            st.rerun()

# ── Tab QR ───────────────────────────────────────────────────────
with tab_qr:
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(
        "<h4 style='color:#F0EDE8;font-weight:700;'>Codigos QR por mesa</h4>",
        unsafe_allow_html=True,
    )
    st.write("Imprime cada QR y pegalo en su mesa. Al escanearlo el cliente abre el chat ya conectado.")
    st.markdown("<br>", unsafe_allow_html=True)

    base_url = st.text_input(
        "URL publica de tu aplicacion",
        value="https://tu-app.streamlit.app",
        help="Cuando publiques en Streamlit Community Cloud, pega aqui tu URL.",
    )

    for mesa in models.get_tables():
        url = qr_generator.build_chat_url(base_url, mesa["qr_token"])
        png = qr_generator.generate_qr_png(url)
        c1, c2 = st.columns([1, 2])
        c1.image(png, width=160)
        c2.markdown(f"**{mesa['label']}**")
        c2.code(url, language=None)
        c2.download_button(
            "Descargar QR",
            data=png,
            file_name=f"qr_{mesa['label'].lower().replace(' ', '_')}.png",
            mime="image/png",
            key=f"dl_{mesa['id']}",
        )
        st.divider()
