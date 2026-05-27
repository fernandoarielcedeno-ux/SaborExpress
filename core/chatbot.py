import re
import sys
import unicodedata
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))
import config
from core import models, payments

ESTADO_TEXTO = {
    "RECIBIDO": "Recibido, en espera de cocina",
    "EN_COCINA": "En preparacion",
    "EN_CAMINO": "En camino",
    "ENTREGADO": "Entregado",
    "CANCELADO": "Cancelado",
}

NUMEROS_ES = {
    "un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3,
    "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
    "ocho": 8, "nueve": 9, "diez": 10,
}

METODOS_PAGO = {
    "efectivo": ["efectivo", "cash", "dinero", "billetes", "en mano", "contado"],
    "tarjeta":  ["tarjeta", "card", "debito", "credito", "visa", "mastercard", "chip"],
    "mercadopago": ["mercadopago", "mercado pago", "mp", "meli"],
    "transferencia": ["transferencia", "transfer", "deposito", "depositar", "spei", "clabe", "banco"],
}

NUMEROS_METODO = {"1": "efectivo", "2": "tarjeta", "3": "mercadopago", "4": "transferencia"}


def _norm(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texto)
    sin_tildes = "".join(c for c in nfkd if not unicodedata.combining(c))
    return sin_tildes.lower().strip()


def _contiene(t: str, opciones) -> bool:
    return any(op in t for op in opciones)


def _es_saludo(t: str) -> bool:
    saludos = ["hola", "buenas", "hey", "buenos dias", "buenas tardes", "buenas noches", "que tal", "ey", "buen dia"]
    return t in saludos or _contiene(t, saludos)


def _es_menu(t: str) -> bool:
    return _contiene(t, ["menu", "carta", "que tienen", "que hay", "ver menu", "inicio", "start", "que venden"])


def _es_ayuda(t: str) -> bool:
    return _contiene(t, ["ayuda", "help", "comandos", "que puedo", "como funciona", "no entiendo", "instrucciones"])


def _es_carrito(t: str) -> bool:
    return _contiene(t, ["carrito", "ver carrito", "mi pedido", "que llevo", "que tengo", "mi orden", "ver pedido"])


def _es_estado(t: str) -> bool:
    return _contiene(t, ["estado", "seguimiento", "donde va", "como va", "rastrear", "mi pedido", "donde esta"])


def _es_pagar(t: str) -> bool:
    return _contiene(t, ["pagar", "checkout", "cobrar", "finalizar", "quiero pagar", "proceder", "listo para pagar", "terminar pedido"])


def _es_vaciar(t: str) -> bool:
    return _contiene(t, ["vaciar", "limpiar carrito", "quitar todo", "empezar de nuevo", "reiniciar", "borrar todo"])


def _es_regresar(t: str) -> bool:
    return _contiene(t, ["regresar", "volver", "atras", "salir", "cancelar pago", "cancelar pedido"])


def _es_si(t: str) -> bool:
    exactos = {"si", "si!", "sip", "yes", "confirmo", "ok", "dale", "va", "andale", "listo", "perfecto", "claro", "correcto", "exacto", "ese", "asi es"}
    return t in exactos or _contiene(t, ["confirmo", "correcto", "esta bien", "adelante", "procede", "si quiero"])


def _es_no(t: str) -> bool:
    exactos = {"no", "nop", "nel", "nope", "mejor no", "no quiero"}
    return t in exactos or _contiene(t, ["no quiero", "mejor no", "cancelar"])


def nueva_sesion() -> dict:
    return {
        "estado": "INICIO",
        "carrito": {},
        "table_id": None,
        "nombre": None,
        "direccion": None,
        "bebida_sugerida": False,
        "totales_pago": None,
    }


def _carrito_add(carrito: dict, pid: int, qty: int) -> dict:
    key = str(pid)
    carrito[key] = carrito.get(key, 0) + qty
    return carrito


def _calcular_totales(carrito: dict) -> dict:
    subtotal = 0.0
    for product_id, qty in carrito.items():
        prod = models.get_product(int(product_id))
        if prod:
            subtotal += prod["price"] * qty
    envio = 0.0 if subtotal >= config.FREE_DELIVERY_FROM else config.DELIVERY_FEE
    if subtotal == 0:
        envio = 0.0
    iva = round(subtotal * config.TAX_RATE, 2)
    total = round(subtotal + envio + iva, 2)
    return {"subtotal": round(subtotal, 2), "delivery_fee": envio, "tax": iva, "total": total}


def _resumen_carrito(carrito: dict) -> str:
    if not carrito:
        return "Tu carrito esta vacio. Escribe *menu* para ver lo que tenemos."
    s = config.CURRENCY_SYMBOL
    lineas = ["*Tu pedido:*"]
    for product_id, qty in carrito.items():
        p = models.get_product(int(product_id))
        if p:
            lineas.append(f"  {qty}x {p['name']} — {s}{p['price'] * qty:.2f}")
    t = _calcular_totales(carrito)
    lineas.append(f"\nSubtotal: {s}{t['subtotal']:.2f}")
    lineas.append("Envio: gratis" if t["delivery_fee"] == 0 else f"Envio: {s}{t['delivery_fee']:.2f}")
    lineas.append(f"IVA (16%): {s}{t['tax']:.2f}")
    lineas.append(f"*TOTAL: {s}{t['total']:.2f}*")
    return "\n".join(lineas)


def _texto_menu() -> str:
    s = config.CURRENCY_SYMBOL
    menu = models.get_menu()
    lineas = [f"*MENU {config.BUSINESS_NAME}*\n"]
    for bloque in menu:
        lineas.append(f"*{bloque['category']}*")
        for item in bloque["items"]:
            desc = f" · {item['description']}" if item.get("description") else ""
            lineas.append(f"  `#{item['id']}` {item['name']}{desc} — {s}{item['price']:.2f}")
        lineas.append("")
    lineas.append("Escribe `#3` para pedir, `2 x #3` para varios, o el nombre del producto.")
    lineas.append("Comandos: *carrito*, *quitar #ID*, *estado*, *pagar*, *ayuda*.")
    return "\n".join(lineas)


def _texto_ayuda() -> str:
    return (
        "*Comandos disponibles:*\n"
        "  `menu` — ver el menu\n"
        "  `#3` — agregar producto al carrito\n"
        "  `2 x #3` — agregar varios\n"
        "  `quiero tacos` — buscar por nombre\n"
        "  `quitar #3` — quitar del carrito\n"
        "  `carrito` — ver tu pedido\n"
        "  `precio #3` — ver precio\n"
        "  `estado` — seguimiento de tu pedido\n"
        "  `pagar` — finalizar pedido\n"
        "  `vaciar` — limpiar carrito\n"
        "  `regresar` — cancelar paso actual"
    )


def _texto_metodos_pago(total: float) -> str:
    s = config.CURRENCY_SYMBOL
    return (
        f"Como deseas pagar *{s}{total:.2f}*?\n\n"
        "  `1` Efectivo — cobro al recibir tu pedido\n"
        "  `2` Tarjeta — cargo en linea (simulado)\n"
        "  `3` MercadoPago\n"
        "  `4` Transferencia bancaria / SPEI\n\n"
        "Escribe el numero o el nombre del metodo."
    )


def _detectar_metodo(t: str) -> str | None:
    if t in NUMEROS_METODO:
        return NUMEROS_METODO[t]
    for metodo, palabras in METODOS_PAGO.items():
        if _contiene(t, palabras):
            return metodo
    return None


def _carrito_tiene_bebida(carrito: dict) -> bool:
    ids_bebidas = {b["id"] for b in models.get_drinks()}
    return any(int(pid) in ids_bebidas for pid in carrito)


def _sugerencia_bebida() -> str:
    bebidas = models.get_drinks()
    if not bebidas:
        return ""
    s = config.CURRENCY_SYMBOL
    opciones = "  ".join(f"`#{b['id']}` {b['name']} {s}{b['price']:.2f}" for b in bebidas)
    return f"\n\nAgregas algo de tomar?\n{opciones}"


def _parse_cantidad_palabra(texto: str) -> int:
    for palabra, num in NUMEROS_ES.items():
        if re.search(rf"\b{palabra}\b", texto):
            return num
    return 1


def _parse_multiples_pedidos(texto: str) -> list:
    resultados = []
    visto = set()
    for m in re.finditer(r"(?:(\d+)\s*[xX×]\s*)?#?(\d+)", texto.replace("×", "x")):
        qty = int(m.group(1)) if m.group(1) else 1
        pid = int(m.group(2))
        if pid in visto:
            continue
        if models.get_product(pid):
            resultados.append((pid, max(1, qty)))
            visto.add(pid)
    return resultados


def _buscar_producto_por_nombre(texto: str) -> list:
    texto_norm = _norm(texto)
    palabras = [p for p in texto_norm.split() if len(p) > 3]
    if not palabras:
        return []
    menu = models.get_menu()
    encontrados = []
    vistos = set()
    for bloque in menu:
        for item in bloque["items"]:
            nombre_norm = _norm(item["name"])
            desc_norm = _norm(item.get("description") or "")
            score = sum(1 for p in palabras if p in nombre_norm or p in desc_norm)
            if score > 0 and item["id"] not in vistos:
                encontrados.append((score, item))
                vistos.add(item["id"])
    encontrados.sort(key=lambda x: -x[0])
    return [item for _, item in encontrados]


def _parse_quitar(texto: str, carrito: dict) -> int | None:
    m = re.search(r"(?:quitar|eliminar|borrar|sacar|quita|saca|remover|no quiero el?)\s+(?:\w+\s+)?#?(\d+)", texto)
    if m:
        pid = int(m.group(1))
        if str(pid) in carrito:
            return pid
    for pid_str in list(carrito.keys()):
        p = models.get_product(int(pid_str))
        if p and _norm(p["name"]) in texto and _contiene(texto, ["quitar", "eliminar", "borrar", "sacar", "no quiero", "quita"]):
            return int(pid_str)
    return None


def _estado_ultimo_pedido(customer_id: int) -> str:
    pedido = models.get_last_order_for_customer(customer_id)
    if not pedido:
        return "Aun no tienes pedidos. Escribe *menu* para hacer el primero."
    estado = ESTADO_TEXTO.get(pedido["status"], pedido["status"])
    s = config.CURRENCY_SYMBOL
    lineas = [f"*Pedido #{pedido['id']}*", f"Estado: {estado}", f"Total: {s}{pedido['total']:.2f}"]
    if pedido.get("items"):
        lineas.append("\nProductos:")
        for it in pedido["items"]:
            lineas.append(f"  {it['quantity']}x {it['name']}")
    return "\n".join(lineas)


def _precio_producto(texto: str) -> str:
    m = re.search(r"#?(\d+)", texto)
    if m:
        p = models.get_product(int(m.group(1)))
        if p:
            return f"{p['name']}: {config.CURRENCY_SYMBOL}{p['price']:.2f}"
    encontrados = _buscar_producto_por_nombre(texto)
    if encontrados:
        s = config.CURRENCY_SYMBOL
        return "\n".join(f"  {p['name']}: {s}{p['price']:.2f}" for p in encontrados[:3])
    return "No encontre ese producto. Escribe *menu* para ver el catalogo."


def _confirmar_metodo_y_crear_orden(metodo: str, sesion: dict, customer_id: int):
    totales = sesion["totales_pago"]
    descripcion = f"Pedido {config.BUSINESS_NAME}"

    if metodo == "efectivo":
        resultado = payments.charge_efectivo(totales["total"])
    elif metodo == "tarjeta":
        resultado = payments.charge_tarjeta(totales["total"])
    elif metodo == "mercadopago":
        resultado = payments.charge_mercadopago(totales["total"], descripcion)
    else:
        resultado = payments.charge_transferencia(totales["total"])

    if not resultado.success:
        sesion["estado"] = "MENU"
        return f"No se pudo procesar el pago: {resultado.message}", sesion, None

    pedido_id = models.create_order(
        customer_id=customer_id,
        cart=sesion["carrito"],
        totals=totales,
        table_id=sesion.get("table_id"),
        payment_ref=resultado.reference,
    )

    sesion["carrito"] = {}
    sesion["estado"] = "MENU"
    sesion["bebida_sugerida"] = False
    sesion["totales_pago"] = None

    if metodo == "transferencia":
        return (
            f"*Pedido #{pedido_id} registrado!*\n\n"
            f"Realiza tu pago con los siguientes datos:\n"
            f"  Banco: *{config.TRANSFERENCIA_BANCO}*\n"
            f"  CLABE: *{config.TRANSFERENCIA_CLABE}*\n"
            f"  Titular: {config.TRANSFERENCIA_TITULAR}\n"
            f"  Monto exacto: *{config.CURRENCY_SYMBOL}{totales['total']:.2f}*\n\n"
            f"Tu pedido se confirma cuando recibamos el comprobante. Gracias!"
        ), sesion, pedido_id
    elif metodo == "efectivo":
        return (
            f"*Pedido #{pedido_id} confirmado!*\n\n"
            f"El repartidor cobrara *{config.CURRENCY_SYMBOL}{totales['total']:.2f}* al momento de la entrega.\n"
            f"Escribe *estado* para seguir tu pedido. Gracias!"
        ), sesion, pedido_id
    elif metodo == "mercadopago" and resultado.checkout_url:
        return (
            f"*Pedido #{pedido_id} confirmado!*\n\n"
            f"Completa tu pago en MercadoPago:\n{resultado.checkout_url}\n\n"
            f"Escribe *estado* para seguir tu pedido. Gracias!"
        ), sesion, pedido_id
    else:
        return (
            f"*Pedido #{pedido_id} confirmado!*\n\n"
            f"Pago procesado. Tu comida ya esta en cocina, tiempo estimado 20-30 min.\n"
            f"Escribe *estado* para seguir tu pedido. Gracias!"
        ), sesion, pedido_id


def procesar_mensaje(texto: str, sesion: dict, customer_id: int):
    t = _norm(texto)
    estado = sesion["estado"]

    if _es_saludo(t):
        sesion["estado"] = "MENU"
        nombre = sesion.get("nombre")
        saludo = f"Hola{', ' + nombre if nombre else ''}! Bienvenido a *{config.BUSINESS_NAME}*.\n\n"
        return saludo + _texto_menu(), sesion, None

    if _es_ayuda(t):
        return _texto_ayuda(), sesion, None

    if _es_menu(t):
        sesion["estado"] = "MENU"
        return _texto_menu(), sesion, None

    if _es_carrito(t) and estado not in ("PEDIR_NOMBRE", "PEDIR_DIRECCION"):
        return _resumen_carrito(sesion["carrito"]), sesion, None

    if _es_estado(t) and estado not in ("PEDIR_NOMBRE", "PEDIR_DIRECCION", "CONFIRMAR", "ELEGIR_PAGO"):
        return _estado_ultimo_pedido(customer_id), sesion, None

    if _es_vaciar(t):
        sesion["carrito"] = {}
        sesion["estado"] = "MENU"
        sesion["bebida_sugerida"] = False
        sesion["totales_pago"] = None
        return "Listo, vacie tu carrito. Escribe *menu* para empezar de nuevo.", sesion, None

    if _es_regresar(t) and estado in ("PEDIR_NOMBRE", "PEDIR_DIRECCION", "CONFIRMAR", "ELEGIR_PAGO"):
        sesion["estado"] = "MENU"
        sesion["totales_pago"] = None
        return f"Regresaste al menu. Tu carrito sigue guardado.\n\n{_resumen_carrito(sesion['carrito'])}", sesion, None

    if _contiene(t, ["precio", "cuanto cuesta", "cuanto vale", "cuanto es", "a cuanto"]):
        return _precio_producto(t), sesion, None

    pid_quitar = _parse_quitar(t, sesion["carrito"])
    if pid_quitar is not None:
        p = models.get_product(pid_quitar)
        del sesion["carrito"][str(pid_quitar)]
        nombre_prod = p["name"] if p else f"#{pid_quitar}"
        if sesion["carrito"]:
            return f"Quite {nombre_prod} del carrito.\n\n{_resumen_carrito(sesion['carrito'])}", sesion, None
        return f"Quite {nombre_prod}. Tu carrito esta vacio. Escribe *menu* para seguir.", sesion, None

    if estado in ("INICIO", "MENU"):

        if _es_pagar(t):
            if not sesion["carrito"]:
                return "Tu carrito esta vacio. Escribe *menu* para ver opciones.", sesion, None
            totales = _calcular_totales(sesion["carrito"])
            sesion["estado"] = "PEDIR_NOMBRE"
            nombre_guardado = sesion.get("nombre")
            if nombre_guardado:
                return f"El pedido va a nombre de *{nombre_guardado}*, correcto? (si / escribe otro nombre)", sesion, None
            return "A nombre de quien va el pedido?", sesion, None

        items_parsed = _parse_multiples_pedidos(texto)
        if items_parsed:
            agregados = []
            for pid, qty in items_parsed:
                sesion["carrito"] = _carrito_add(sesion["carrito"], pid, qty)
                p = models.get_product(pid)
                agregados.append(f"{qty}x {p['name']}")
            sesion["estado"] = "MENU"
            respuesta = f"Agregue: {', '.join(agregados)}.\n\n{_resumen_carrito(sesion['carrito'])}"
            if not sesion["bebida_sugerida"] and not _carrito_tiene_bebida(sesion["carrito"]):
                respuesta += _sugerencia_bebida()
                sesion["bebida_sugerida"] = True
            respuesta += "\n\nEscribe otro numero, *carrito* o *pagar*."
            return respuesta, sesion, None

        PALABRAS_AGREGAR = ["quiero", "dame", "quisiera", "ponme", "agrega", "agregar", "pido", "deme", "un", "una", "dos", "tres", "cuatro", "cinco", "order", "pideme"]
        encontrados_nombre = _buscar_producto_por_nombre(t)
        if encontrados_nombre and _contiene(t, PALABRAS_AGREGAR):
            if len(encontrados_nombre) == 1:
                prod = encontrados_nombre[0]
                qty = _parse_cantidad_palabra(t)
                sesion["carrito"] = _carrito_add(sesion["carrito"], prod["id"], qty)
                sesion["estado"] = "MENU"
                respuesta = f"Agregue {qty}x {prod['name']}.\n\n{_resumen_carrito(sesion['carrito'])}"
                if not sesion["bebida_sugerida"] and not _carrito_tiene_bebida(sesion["carrito"]):
                    respuesta += _sugerencia_bebida()
                    sesion["bebida_sugerida"] = True
                respuesta += "\n\nEscribe otro numero, *carrito* o *pagar*."
                return respuesta, sesion, None
            s = config.CURRENCY_SYMBOL
            opciones = "\n".join(f"  `#{p['id']}` {p['name']} — {s}{p['price']:.2f}" for p in encontrados_nombre[:4])
            return f"Encontre varias opciones, cual quieres?\n{opciones}", sesion, None

        if encontrados_nombre:
            s = config.CURRENCY_SYMBOL
            opciones = "\n".join(f"  `#{p['id']}` {p['name']} — {s}{p['price']:.2f}" for p in encontrados_nombre[:4])
            return f"Encontre estos productos:\n{opciones}\n\nEscribe `#ID` para agregar.", sesion, None

        return (
            "No entendi bien. Prueba con:\n"
            "  `#3` — pedir por numero\n"
            "  `quiero tacos` — buscar por nombre\n"
            "  `menu` — ver todo el catalogo\n"
            "  `ayuda` — lista de comandos"
        ), sesion, None

    if estado == "PEDIR_NOMBRE":
        if _es_si(t) and sesion.get("nombre"):
            sesion["estado"] = "PEDIR_DIRECCION"
            return "Cual es tu direccion de entrega? (o escribe *recoger* si pasan por aqui)", sesion, None
        sesion["nombre"] = texto.strip().title()
        models.update_customer(customer_id, name=sesion["nombre"])
        sesion["estado"] = "PEDIR_DIRECCION"
        return f"Gracias, {sesion['nombre']}. Cual es tu direccion de entrega? (o escribe *recoger*)", sesion, None

    if estado == "PEDIR_DIRECCION":
        sesion["direccion"] = "Recoge en tienda" if _contiene(t, ["recoger", "paso por ahi", "para llevar", "yo recojo"]) else texto.strip()
        models.update_customer(customer_id, address=sesion["direccion"])
        sesion["estado"] = "CONFIRMAR"
        resumen = _resumen_carrito(sesion["carrito"])
        return (
            f"{resumen}\n\n"
            f"Entrega: {sesion['direccion']}\n\n"
            f"Confirmas el pedido? Escribe *si* o *no*."
        ), sesion, None

    if estado == "CONFIRMAR":
        if _es_si(t):
            totales = _calcular_totales(sesion["carrito"])
            sesion["totales_pago"] = totales
            sesion["estado"] = "ELEGIR_PAGO"
            return _texto_metodos_pago(totales["total"]), sesion, None
        if _es_no(t):
            sesion["estado"] = "MENU"
            return "Sin problema. Tu carrito sigue guardado, escribe *pagar* cuando quieras continuar.", sesion, None
        if _parse_multiples_pedidos(texto):
            return "Estas en el paso de confirmacion. Escribe *si* para confirmar o *no* para regresar al carrito.", sesion, None
        return "Escribe *si* para confirmar tu pedido o *no* para cancelar.", sesion, None

    if estado == "ELEGIR_PAGO":
        metodo = _detectar_metodo(t)
        if metodo:
            if metodo == "efectivo":
                return _confirmar_metodo_y_crear_orden("efectivo", sesion, customer_id)
            sesion["metodo_pendiente"] = metodo
            sesion["estado"] = "PAGO_FORMULARIO"
            nombres = {"tarjeta": "Tarjeta", "mercadopago": "MercadoPago", "transferencia": "Transferencia bancaria"}
            return f"Abriendo pantalla de pago con *{nombres[metodo]}*...", sesion, None
        totales = sesion.get("totales_pago") or _calcular_totales(sesion["carrito"])
        return (
            f"No reconoci ese metodo. Por favor elige:\n\n"
            f"{_texto_metodos_pago(totales['total'])}"
        ), sesion, None

    if estado == "PAGO_FORMULARIO":
        if _es_regresar(t) or _es_no(t):
            sesion["estado"] = "ELEGIR_PAGO"
            sesion["metodo_pendiente"] = None
            totales = sesion.get("totales_pago") or _calcular_totales(sesion["carrito"])
            return _texto_metodos_pago(totales["total"]), sesion, None
        return "Usa el formulario de pago en pantalla, o escribe *regresar* para elegir otro metodo.", sesion, None

    sesion["estado"] = "MENU"
    return _texto_menu(), sesion, None
