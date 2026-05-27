import sys
import sqlite3
from pathlib import Path
import streamlit as st

sys.path.append(str(Path(__file__).resolve().parent.parent))
import config
from database import db
from core import models

db.setup()

st.set_page_config(
    page_title=f"Cocina · {config.BUSINESS_NAME}",
    page_icon=None,
    layout="wide",
)

css_path = config.ASSETS_DIR / "styles.css"
if css_path.exists():
    st.markdown(f"<style>{css_path.read_text()}</style>", unsafe_allow_html=True)

logo_path = config.ASSETS_DIR / "logo.svg"
if logo_path.exists():
    st.logo(str(logo_path), size="large")

if "confirmar_cancelar" not in st.session_state:
    st.session_state.confirmar_cancelar = None
if "ocultar_pedidos" not in st.session_state:
    st.session_state.ocultar_pedidos = []

st.markdown(
    "<h2 style='color:#F0EDE8;font-weight:800;margin-bottom:4px;'>Tablero de Cocina</h2>",
    unsafe_allow_html=True,
)
st.markdown(
    "<div class='divider-accent' style='height:2px;background:linear-gradient(90deg,#FF7A18,#FF4D2D,transparent);margin-bottom:18px;'></div>",
    unsafe_allow_html=True,
)

SIGUIENTE = {"RECIBIDO": "EN_COCINA", "EN_COCINA": "EN_CAMINO", "EN_CAMINO": "ENTREGADO"}
ETIQUETA_BOTON = {"RECIBIDO": "Empezar a cocinar", "EN_COCINA": "Marcar en camino", "EN_CAMINO": "Marcar entregado"}
BADGE_CLASS = {
    "RECIBIDO": "badge badge-recibido",
    "EN_COCINA": "badge badge-cocina",
    "EN_CAMINO": "badge badge-camino",
    "ENTREGADO": "badge badge-entregado",
}


def _cancelar_directo(pid: int):
    conn = sqlite3.connect(str(config.DB_PATH), isolation_level=None, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("UPDATE orders SET status='CANCELADO' WHERE id=?;", (pid,))
    conn.close()
    st.session_state.ocultar_pedidos = list(st.session_state.ocultar_pedidos) + [pid]


@st.fragment(run_every=2)
def tablero():
    ocultar = [int(x) for x in st.session_state.ocultar_pedidos]
    todos = models.get_orders_by_status(["RECIBIDO", "EN_COCINA", "EN_CAMINO"])
    activos = [p for p in todos if int(p["id"]) not in ocultar]

    if not activos:
        st.success("No hay pedidos pendientes. Cocina al dia.")
        return

    st.markdown(
        f"<p style='color:#888;font-size:.9rem;margin-bottom:20px;'>"
        f"<strong style='color:#F0EDE8;'>{len(activos)}</strong> pedido(s) activo(s)</p>",
        unsafe_allow_html=True,
    )
    columnas = st.columns(3)
    for i, pedido in enumerate(activos):
        pid = int(pedido["id"])
        num = i + 1
        detalle = models.get_order(pid)
        badge_cls = BADGE_CLASS.get(pedido["status"], "badge")

        with columnas[i % 3]:
            with st.container(border=True):
                st.markdown(
                    f"<div style='display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;'>"
                    f"<span style='font-weight:700;font-size:1.05rem;color:#F0EDE8;'>Pedido #{num}</span>"
                    f"<span class='{badge_cls}'>{pedido['status'].replace('_',' ')}</span>"
                    f"</div>",
                    unsafe_allow_html=True,
                )
                st.caption(f"{pedido['created_at']}  ·  {pedido.get('table_label') or 'Domicilio'}")
                st.write(f"**Cliente:** {pedido['customer_name'] or 'Sin nombre'}")
                st.divider()
                for it in detalle["items"]:
                    st.write(f"{it['quantity']}x  {it['name']}")
                st.markdown(
                    f"<p style='font-weight:700;color:#FF7A18;font-size:1rem;margin-top:8px;'>"
                    f"Total: {config.CURRENCY_SYMBOL}{pedido['total']:.2f}</p>",
                    unsafe_allow_html=True,
                )

                siguiente = SIGUIENTE.get(pedido["status"])
                if siguiente:
                    if st.button(ETIQUETA_BOTON[pedido["status"]], key=f"av_{pid}", use_container_width=True, type="primary"):
                        models.update_order_status(pid, siguiente)
                        st.rerun()

                if st.session_state.confirmar_cancelar == pid:
                    st.markdown(
                        "<div style='background:#2A0D0D;border:1px solid #5C1A1A;"
                        "border-radius:10px;padding:12px 14px;margin-top:8px;'>"
                        "<p style='color:#F5F5F5;font-size:.9rem;font-weight:600;margin:0 0 10px;'>"
                        "¿Seguro que quieres cancelar?</p>"
                        "</div>",
                        unsafe_allow_html=True,
                    )
                    col_si, col_no = st.columns(2)
                    if col_si.button("Si, cancelar", key=f"si_{pid}", use_container_width=True, type="primary"):
                        _cancelar_directo(pid)
                        st.session_state.confirmar_cancelar = None
                        st.rerun()
                    if col_no.button("No, regresar", key=f"no_{pid}", use_container_width=True):
                        st.session_state.confirmar_cancelar = None
                        st.rerun()
                else:
                    if st.button("Cancelar pedido", key=f"can_{pid}", use_container_width=True):
                        st.session_state.confirmar_cancelar = pid
                        st.rerun()


tablero()
