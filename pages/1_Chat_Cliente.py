import sys
from pathlib import Path
import streamlit as st

sys.path.append(str(Path(__file__).resolve().parent.parent))
import config
from database import db
from core import models, chatbot

db.setup()

st.set_page_config(
    page_title=f"Chat · {config.BUSINESS_NAME}",
    page_icon=None,
    layout="centered",
)

css_path = config.ASSETS_DIR / "styles.css"
if css_path.exists():
    st.markdown(f"<style>{css_path.read_text()}</style>", unsafe_allow_html=True)

logo_path = config.ASSETS_DIR / "logo.svg"
if logo_path.exists():
    st.logo(str(logo_path), size="large")

st.markdown(
    f"<div class='barra-chat'>{config.BUSINESS_NAME} &nbsp;·&nbsp; en linea</div>",
    unsafe_allow_html=True,
)

if "phone" not in st.session_state:
    st.session_state.phone = None

if st.session_state.phone is None:
    st.markdown("<br>", unsafe_allow_html=True)
    st.write("Ingresa tu numero para entrar al chat:")
    telefono = st.text_input("Numero", placeholder="5512345678", label_visibility="collapsed")
    if st.button("Entrar", use_container_width=True, type="primary") and telefono.strip():
        cliente = models.get_or_create_customer(telefono.strip())
        st.session_state.phone = telefono.strip()
        st.session_state.customer_id = cliente["id"]
        st.session_state.sesion = chatbot.nueva_sesion()
        token = st.query_params.get("mesa")
        if token:
            mesa = models.get_table_by_token(token)
            if mesa:
                st.session_state.sesion["table_id"] = mesa["id"]
                st.toast(f"Conectado a {mesa['label']}")
        models.clear_messages(cliente["id"])
        models.save_message(
            cliente["id"], "bot",
            f"Hola! Bienvenido a *{config.BUSINESS_NAME}*.\nEscribe *menu* para ver lo que tenemos."
        )
        st.rerun()
    st.stop()

customer_id = st.session_state.customer_id
sesion = st.session_state.sesion
estado_actual = sesion.get("estado", "MENU")
metodo = sesion.get("metodo_pendiente")
totales = sesion.get("totales_pago") or {}
total = totales.get("total", 0.0)
s = config.CURRENCY_SYMBOL

EN_PAGO = estado_actual in ("ELEGIR_PAGO", "PAGO_FORMULARIO")

MAPA_METODO = {
    "1": "efectivo", "efectivo": "efectivo", "cash": "efectivo",
    "2": "tarjeta", "tarjeta": "tarjeta", "card": "tarjeta", "debito": "tarjeta", "credito": "tarjeta",
    "3": "mercadopago", "mp": "mercadopago", "mercado": "mercadopago",
    "4": "transferencia", "transfer": "transferencia", "spei": "transferencia", "deposito": "transferencia",
}

if not EN_PAGO:
    for m in models.get_messages(customer_id):
        clase = "burbuja-cliente" if m["role"] == "user" else "burbuja-bot"
        contenido = m["content"].replace("\n", "<br>")
        st.markdown(f"<div class='{clase}'>{contenido}</div>", unsafe_allow_html=True)


def _finalizar_pago(metodo_key: str):
    resp, nuevo_sesion, pedido_id = chatbot._confirmar_metodo_y_crear_orden(
        metodo_key, sesion, customer_id
    )
    st.session_state.sesion = nuevo_sesion
    models.clear_messages(customer_id)
    models.save_message(customer_id, "bot", resp)
    if pedido_id:
        st.balloons()
    st.rerun()


def _seleccionar_metodo(met: str):
    if met == "efectivo":
        _finalizar_pago("efectivo")
    else:
        sesion["metodo_pendiente"] = met
        sesion["estado"] = "PAGO_FORMULARIO"
        st.session_state.sesion = sesion
        st.rerun()


def _volver_a_elegir():
    sesion["estado"] = "ELEGIR_PAGO"
    sesion["metodo_pendiente"] = None
    st.session_state.sesion = sesion
    st.rerun()


if estado_actual == "ELEGIR_PAGO":
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(
        f"<div style='background:#1C1C1C;border:1px solid #2D2D2D;border-radius:16px;padding:20px 20px 14px;'>"
        f"<p style='color:#FF7A18;font-weight:700;font-size:.85rem;letter-spacing:.5px;margin:0 0 4px;'>METODO DE PAGO</p>"
        f"<p style='color:#888;font-size:.85rem;margin:0;'>Total: <strong style='color:#F0EDE8;font-size:1.1rem;'>{s}{total:.2f}</strong></p>"
        f"</div>",
        unsafe_allow_html=True,
    )
    st.markdown("<br>", unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    if c1.button("1 · Efectivo", use_container_width=True, type="primary"):
        _seleccionar_metodo("efectivo")
    if c2.button("2 · Tarjeta", use_container_width=True):
        _seleccionar_metodo("tarjeta")
    c3, c4 = st.columns(2)
    if c3.button("3 · MercadoPago", use_container_width=True):
        _seleccionar_metodo("mercadopago")
    if c4.button("4 · Transferencia", use_container_width=True):
        _seleccionar_metodo("transferencia")
    st.markdown("<br>", unsafe_allow_html=True)
    txt = st.chat_input("Escribe 1, 2, 3 o 4 para elegir metodo...")
    if txt:
        met = MAPA_METODO.get(txt.strip().lower())
        if met:
            _seleccionar_metodo(met)
        else:
            st.toast("Escribe 1 (efectivo), 2 (tarjeta), 3 (MercadoPago) o 4 (transferencia).")

elif estado_actual == "PAGO_FORMULARIO" and metodo:
    st.markdown("<br>", unsafe_allow_html=True)

    if metodo == "tarjeta":
        st.markdown(
            f"<div style='background:#1C1C1C;border:1px solid #2D2D2D;border-radius:16px;padding:20px;'>"
            f"<p style='color:#FF7A18;font-weight:700;font-size:.85rem;letter-spacing:.5px;margin:0 0 4px;'>PAGO CON TARJETA</p>"
            f"<p style='color:#888;font-size:.85rem;margin:0;'>Total: <strong style='color:#F0EDE8;'>{s}{total:.2f}</strong></p>"
            f"</div>",
            unsafe_allow_html=True,
        )
        st.markdown("<br>", unsafe_allow_html=True)
        numero = st.text_input("Numero de tarjeta", placeholder="1234  5678  9012  3456", max_chars=19)
        nombre_t = st.text_input("Nombre del titular")
        c1, c2 = st.columns(2)
        vence = c1.text_input("Vencimiento", placeholder="MM/AA", max_chars=5)
        cvv = c2.text_input("CVV", placeholder="•••", max_chars=4, type="password")
        st.markdown("<br>", unsafe_allow_html=True)
        ca, cb = st.columns(2)
        if ca.button(f"Pagar {s}{total:.2f}", use_container_width=True, type="primary"):
            if not all([numero, nombre_t, vence, cvv]):
                st.error("Completa todos los campos.")
            else:
                _finalizar_pago("tarjeta")
        if cb.button("Elegir otro metodo", use_container_width=True):
            _volver_a_elegir()

    elif metodo == "mercadopago":
        st.markdown(
            "<div style='background:#009EE3;border-radius:16px;padding:20px;'>"
            "<p style='color:#fff;font-weight:800;font-size:1.05rem;margin:0 0 2px;'>MercadoPago</p>"
            "<p style='color:rgba(255,255,255,.8);font-size:.82rem;margin:0;'>Pago seguro en linea</p>"
            "</div>",
            unsafe_allow_html=True,
        )
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown(
            f"<div style='background:#1C1C1C;border:1px solid #2D2D2D;border-radius:12px;padding:18px 20px;'>"
            f"<p style='color:#888;font-size:.82rem;margin:0 0 4px;'>Total a pagar</p>"
            f"<p style='color:#F0EDE8;font-size:1.7rem;font-weight:800;margin:0;'>{s}{total:.2f}</p>"
            f"</div>",
            unsafe_allow_html=True,
        )
        st.markdown("<br>", unsafe_allow_html=True)
        email = st.text_input("Email de MercadoPago", placeholder="tucorreo@email.com")
        st.markdown("<br>", unsafe_allow_html=True)
        ca, cb = st.columns(2)
        if ca.button("Pagar con MercadoPago", use_container_width=True, type="primary"):
            if not email or "@" not in email:
                st.error("Ingresa un email valido.")
            else:
                _finalizar_pago("mercadopago")
        if cb.button("Elegir otro metodo", use_container_width=True):
            _volver_a_elegir()

    elif metodo == "transferencia":
        st.markdown(
            f"<div style='background:#1C1C1C;border:1px solid #2D2D2D;border-radius:16px;padding:20px;'>"
            f"<p style='color:#FF7A18;font-weight:700;font-size:.85rem;letter-spacing:.5px;margin:0 0 14px;'>TRANSFERENCIA / SPEI</p>"
            f"<p style='color:#888;font-size:.78rem;margin:0 0 2px;'>Banco</p>"
            f"<p style='color:#F0EDE8;font-weight:600;margin:0 0 10px;'>{config.TRANSFERENCIA_BANCO}</p>"
            f"<p style='color:#888;font-size:.78rem;margin:0 0 2px;'>CLABE interbancaria</p>"
            f"<p style='color:#F0EDE8;font-weight:600;letter-spacing:2px;margin:0 0 10px;'>{config.TRANSFERENCIA_CLABE}</p>"
            f"<p style='color:#888;font-size:.78rem;margin:0 0 2px;'>Titular</p>"
            f"<p style='color:#F0EDE8;font-weight:600;margin:0 0 10px;'>{config.TRANSFERENCIA_TITULAR}</p>"
            f"<p style='color:#888;font-size:.78rem;margin:0 0 2px;'>Monto exacto</p>"
            f"<p style='color:#FF7A18;font-size:1.5rem;font-weight:800;margin:0;'>{s}{total:.2f}</p>"
            f"</div>",
            unsafe_allow_html=True,
        )
        st.markdown("<br>", unsafe_allow_html=True)
        st.caption("Confirma aqui una vez realizada la transferencia.")
        ca, cb = st.columns(2)
        if ca.button("Ya realize mi transferencia", use_container_width=True, type="primary"):
            _finalizar_pago("transferencia")
        if cb.button("Elegir otro metodo", use_container_width=True):
            _volver_a_elegir()

else:
    texto = st.chat_input("Escribe un mensaje...")
    if texto:
        models.save_message(customer_id, "user", texto)
        respuesta, st.session_state.sesion, pedido_id = chatbot.procesar_mensaje(
            texto, st.session_state.sesion, customer_id
        )
        models.save_message(customer_id, "bot", respuesta)
        if pedido_id:
            st.balloons()
        st.rerun()

with st.sidebar:
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("Limpiar conversacion", use_container_width=True):
        models.clear_messages(customer_id)
        st.session_state.sesion = chatbot.nueva_sesion()
        models.save_message(
            customer_id, "bot",
            f"Hola de nuevo! En que te puedo ayudar?\nEscribe *menu* para ver lo que tenemos."
        )
        st.rerun()
    if st.button("Cambiar de numero", use_container_width=True):
        for k in ("phone", "customer_id", "sesion"):
            st.session_state.pop(k, None)
        st.rerun()
