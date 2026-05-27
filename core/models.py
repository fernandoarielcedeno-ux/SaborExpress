import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))
import config
from database.db import get_connection


def get_or_create_customer(phone: str, name: str = None) -> dict:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM customers WHERE phone = ?;", (phone,))
    row = cur.fetchone()
    if row is None:
        cur.execute(
            "INSERT INTO customers (phone, name) VALUES (?, ?);", (phone, name)
        )
        conn.commit()
        cur.execute("SELECT * FROM customers WHERE phone = ?;", (phone,))
        row = cur.fetchone()
    conn.close()
    return dict(row)


def update_customer(customer_id: int, name: str = None, address: str = None) -> None:
    conn = get_connection()
    if name is not None:
        conn.execute("UPDATE customers SET name = ? WHERE id = ?;", (name, customer_id))
    if address is not None:
        conn.execute("UPDATE customers SET address = ? WHERE id = ?;", (address, customer_id))
    conn.commit()
    conn.close()


def get_menu() -> list:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM categories ORDER BY sort_order;")
    categorias = cur.fetchall()
    menu = []
    for cat in categorias:
        cur.execute(
            "SELECT * FROM products WHERE category_id = ? AND is_available = 1 ORDER BY id;",
            (cat["id"],),
        )
        items = [dict(p) for p in cur.fetchall()]
        if items:
            menu.append({"category": cat["name"], "items": items})
    conn.close()
    return menu


def get_product(product_id: int) -> dict | None:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM products WHERE id = ?;", (product_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def add_product(category_id, name, description, price, emoji="🍽️") -> None:
    conn = get_connection()
    conn.execute(
        "INSERT INTO products (category_id, name, description, price, emoji) "
        "VALUES (?, ?, ?, ?, ?);",
        (category_id, name, description, price, emoji),
    )
    conn.commit()
    conn.close()


def set_availability(product_id: int, available: bool) -> None:
    conn = get_connection()
    conn.execute(
        "UPDATE products SET is_available = ? WHERE id = ?;",
        (1 if available else 0, product_id),
    )
    conn.commit()
    conn.close()


def get_categories() -> list:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM categories ORDER BY sort_order;")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_drinks() -> list:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """SELECT p.* FROM products p
           JOIN categories c ON c.id = p.category_id
           WHERE c.name = ? AND p.is_available = 1 ORDER BY p.id;""",
        (config.DRINKS_CATEGORY,),
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_tables() -> list:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM tables ORDER BY id;")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_table_by_token(token: str) -> dict | None:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM tables WHERE qr_token = ?;", (token,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def create_order(customer_id, cart, totals, table_id=None, payment_ref=None) -> int:
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO orders
               (customer_id, table_id, status, subtotal, delivery_fee,
                tax, total, payment_ref, is_paid)
               VALUES (?, ?, 'RECIBIDO', ?, ?, ?, ?, ?, ?);""",
            (
                customer_id, table_id, totals["subtotal"], totals["delivery_fee"],
                totals["tax"], totals["total"], payment_ref, 1 if payment_ref else 0,
            ),
        )
        order_id = cur.lastrowid
        for product_id, qty in cart.items():
            prod = get_product(int(product_id))
            cur.execute(
                "INSERT INTO order_items (order_id, product_id, quantity, unit_price) "
                "VALUES (?, ?, ?, ?);",
                (order_id, product_id, qty, prod["price"]),
            )
        conn.commit()
        return order_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_order(order_id: int) -> dict | None:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """SELECT o.*, c.name AS customer_name, c.phone, t.label AS table_label
           FROM orders o
           JOIN customers c ON c.id = o.customer_id
           LEFT JOIN tables t ON t.id = o.table_id
           WHERE o.id = ?;""",
        (order_id,),
    )
    row = cur.fetchone()
    if row is None:
        conn.close()
        return None
    order = dict(row)
    cur.execute(
        """SELECT oi.quantity, oi.unit_price, p.name, p.emoji
           FROM order_items oi JOIN products p ON p.id = oi.product_id
           WHERE oi.order_id = ?;""",
        (order_id,),
    )
    order["items"] = [dict(r) for r in cur.fetchall()]
    conn.close()
    return order


def get_last_order_for_customer(customer_id: int) -> dict | None:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT id FROM orders WHERE customer_id = ? ORDER BY id DESC LIMIT 1;",
        (customer_id,),
    )
    row = cur.fetchone()
    conn.close()
    return get_order(row["id"]) if row else None


def get_orders_by_status(statuses: list) -> list:
    conn = get_connection()
    cur = conn.cursor()
    placeholders = ",".join("?" * len(statuses))
    cur.execute(
        f"""SELECT o.id, o.status, o.total, o.created_at,
                   c.name AS customer_name, t.label AS table_label
            FROM orders o
            JOIN customers c ON c.id = o.customer_id
            LEFT JOIN tables t ON t.id = o.table_id
            WHERE o.status IN ({placeholders})
            ORDER BY o.created_at ASC;""",
        statuses,
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def update_order_status(order_id: int, status: str) -> None:
    conn = get_connection()
    conn.execute("UPDATE orders SET status = ? WHERE id = ?;", (status, order_id))
    conn.commit()
    conn.close()


def sales_summary(day: str = None) -> dict:
    conn = get_connection()
    cur = conn.cursor()
    if day is None:
        day = "now"
        where = "DATE(created_at) = DATE('now', 'localtime')"
        params = ()
    else:
        where = "DATE(created_at) = DATE(?)"
        params = (day,)
    cur.execute(
        f"""SELECT COUNT(*) AS pedidos, COALESCE(SUM(total), 0) AS ventas
            FROM orders WHERE is_paid = 1 AND status != 'CANCELADO' AND {where};""",
        params,
    )
    row = dict(cur.fetchone())
    conn.close()
    row["ticket_promedio"] = (row["ventas"] / row["pedidos"]) if row["pedidos"] else 0
    return row


def sales_by_day(days: int = 7) -> list:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """SELECT DATE(created_at) AS dia, COALESCE(SUM(total), 0) AS ventas
           FROM orders
           WHERE is_paid = 1 AND status != 'CANCELADO'
             AND DATE(created_at) >= DATE('now', 'localtime', ?)
           GROUP BY DATE(created_at) ORDER BY dia ASC;""",
        (f"-{days - 1} days",),
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def top_products(limit: int = 5) -> list:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """SELECT p.name, p.emoji, SUM(oi.quantity) AS unidades,
                  SUM(oi.quantity * oi.unit_price) AS ingresos
           FROM order_items oi
           JOIN products p ON p.id = oi.product_id
           JOIN orders o ON o.id = oi.order_id
           WHERE o.is_paid = 1 AND o.status != 'CANCELADO'
           GROUP BY p.id ORDER BY unidades DESC LIMIT ?;""",
        (limit,),
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def save_message(customer_id: int, role: str, content: str) -> None:
    conn = get_connection()
    conn.execute(
        "INSERT INTO messages (customer_id, role, content) VALUES (?, ?, ?);",
        (customer_id, role, content),
    )
    conn.commit()
    conn.close()


def get_messages(customer_id: int) -> list:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT role, content, created_at FROM messages "
        "WHERE customer_id = ? ORDER BY id ASC;",
        (customer_id,),
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def clear_messages(customer_id: int) -> None:
    conn = get_connection()
    conn.execute("DELETE FROM messages WHERE customer_id = ?;", (customer_id,))
    conn.commit()
    conn.close()


def reset_orders() -> None:
    conn = get_connection()
    conn.execute("DELETE FROM order_items;")
    conn.execute("DELETE FROM orders;")
    conn.execute("DELETE FROM sqlite_sequence WHERE name='orders';")
    conn.execute("DELETE FROM sqlite_sequence WHERE name='order_items';")
    conn.commit()
    conn.close()
