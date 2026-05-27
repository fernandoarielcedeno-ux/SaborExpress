import sqlite3
import secrets
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))
import config


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(config.DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    schema_path = Path(__file__).resolve().parent / "schema.sql"
    with open(schema_path, "r", encoding="utf-8") as f:
        schema_sql = f.read()
    conn = get_connection()
    conn.executescript(schema_sql)
    conn.commit()
    conn.close()


def seed_db() -> None:
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) AS n FROM categories;")
    if cur.fetchone()["n"] > 0:
        conn.close()
        return

    categorias = [("Tacos", 1), ("Hamburguesas", 2), ("Bebidas", 3), ("Postres", 4)]
    cur.executemany(
        "INSERT INTO categories (name, sort_order) VALUES (?, ?);", categorias
    )

    productos = [
        (1, "Taco de Pastor", "Con piña, cebolla y cilantro", 22.0, "🌮"),
        (1, "Taco de Suadero", "Suadero jugoso con salsa verde", 24.0, "🌮"),
        (1, "Orden de 5 Tacos", "Surtido a elegir", 100.0, "🌮"),
        (2, "Hamburguesa Clásica", "Carne, queso, lechuga y tomate", 85.0, "🍔"),
        (2, "Hamburguesa Doble", "Doble carne, doble queso", 120.0, "🍔"),
        (3, "Refresco 600ml", "Coca, Sprite o Fanta", 25.0, "🥤"),
        (3, "Agua de Horchata 1L", "Hecha en casa", 35.0, "🥛"),
        (4, "Flan Napolitano", "Porción individual", 30.0, "🍮"),
        (4, "Churros (5 pzas)", "Con cajeta", 45.0, "🍩"),
    ]
    cur.executemany(
        "INSERT INTO products (category_id, name, description, price, emoji) "
        "VALUES (?, ?, ?, ?, ?);",
        productos,
    )

    for label in ["Mesa 1", "Mesa 2", "Mesa 3", "Para llevar"]:
        token = secrets.token_hex(4)
        cur.execute(
            "INSERT INTO tables (label, qr_token) VALUES (?, ?);", (label, token)
        )

    conn.commit()
    conn.close()


def setup() -> None:
    init_db()
    seed_db()


if __name__ == "__main__":
    setup()
    print(f"Base de datos lista en: {config.DB_PATH}")
