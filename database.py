
import sqlite3
from werkzeug.security import generate_password_hash


DB_NAME = "ecom.db"


# ==========================================================
# DATABASE CONNECTION
# ==========================================================

def get_db():
    conn = sqlite3.connect(DB_NAME, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# ==========================================================
# INITIALIZE DATABASE
# ==========================================================

def init_db():
    conn = get_db()

    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'customer'
            );

            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT,
                price REAL NOT NULL CHECK (price >= 0),
                stock INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
                category TEXT,
                image_url TEXT
            );

            CREATE TABLE IF NOT EXISTS cart_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                product_id INTEGER NOT NULL REFERENCES products(id),
                quantity INTEGER NOT NULL CHECK (quantity > 0),
                UNIQUE (user_id, product_id)
            );

            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                total REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'placed',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL REFERENCES orders(id),
                product_id INTEGER NOT NULL REFERENCES products(id),
                quantity INTEGER NOT NULL,
                price_at_purchase REAL NOT NULL
            );
        """)

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# ==========================================================
# SEED SAMPLE PRODUCTS
# ==========================================================


# ==========================================================
# SEED SAMPLE PRODUCTS AND UPDATE PRODUCT IMAGES
# ==========================================================

def seed_products():
    """Insert sample products if missing and update their image paths."""

    conn = get_db()

    try:
        sample = [
            (
                "Wireless Mouse",
                "Compact 2.4GHz wireless mouse",
                599.0, 25, "Electronics",
                "/static/images/wirelessmouse.jpeg"
            ),
            (
                "Mechanical Keyboard",
                "Blue-switch backlit keyboard",
                2499.0, 10, "Electronics",
                "/static/images/mechanical_keyboard.jpeg"
            ),
            (
                "USB-C Cable",
                "1 metre fast-charging cable",
                199.0, 80, "Electronics",
                "/static/images/usb_c_cable.jpeg"
            ),
            (
                "Notebook A5",
                "200 pages, ruled",
                120.0, 100, "Stationery",
                "/static/images/notebook-a5.jpeg"
            ),
            (
                "Gel Pen Pack",
                "Pack of 10 blue gel pens",
                90.0, 150, "Stationery",
                "/static/images/gel-pen-pack.jpeg"
            ),
            (
                "Desk Lamp",
                "LED lamp with adjustable arm",
                899.0, 15, "Home",
                "/static/images/desk-lamp.jpeg"
            ),
            (
                "Water Bottle",
                "1 litre steel bottle",
                450.0, 40, "Home",
                "/static/images/water-bottle.jpg"
            ),
            (
                "Backpack",
                "Water-resistant 25L backpack",
                1299.0, 12, "Bags",
                "/static/images/backpack.jpeg"
            ),
        ]

        for product in sample:

            name, description, price, stock, category, image_url = product

            existing = conn.execute(
                "SELECT id FROM products WHERE name = ?",
                (name,)
            ).fetchone()

            if existing:
                # Update only the image path.
                # Existing price, stock and other details remain unchanged.
                conn.execute(
                    """
                    UPDATE products
                    SET image_url = ?
                    WHERE id = ?
                    """,
                    (image_url, existing["id"])
                )

            else:
                # Insert a new product with its image path.
                conn.execute(
                    """
                    INSERT INTO products
                    (name, description, price, stock, category, image_url)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    product
                )

        conn.commit()

        print("Products and image paths updated successfully!")

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()



# ==========================================================
# SEED DEFAULT ADMIN
# ==========================================================

def seed_admin():
    """Create a default admin only if no admin exists."""

    conn = get_db()

    try:
        exists = conn.execute(
            "SELECT 1 FROM users WHERE role = ? LIMIT 1",
            ("admin",)
        ).fetchone()

        if not exists:

            conn.execute(
                """
                INSERT INTO users
                (name, email, password_hash, role)
                VALUES (?, ?, ?, ?)
                """,
                (
                    "Admin",
                    "admin@shop.com",
                    generate_password_hash("admin123"),
                    "admin"
                )
            )

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()
