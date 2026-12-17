import re
import sqlite3
from functools import wraps
from flask import Flask, jsonify, request, render_template, session
from werkzeug.security import check_password_hash, generate_password_hash
from database import get_db, init_db, seed_products, seed_admin
app = Flask(__name__)
app.secret_key = "change-this-secret-key"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ---------- Decorators ----------

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Login required"}), 401
        return f(*args, **kwargs)
    return wrapper


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Login required"}), 401
        if session.get("role") != "admin":
            return jsonify({"error": "Admin access required"}), 403
        return f(*args, **kwargs)
    return wrapper


# ---------- Helpers ----------

def find_product(conn, product_id):
    return conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()


def validate_product(data):
    """Returns (clean_data, errors). If errors is not empty, clean_data is None."""
    errors = []

    if not isinstance(data, dict):
        return None, ["Request body must be a JSON object"]

    name = str(data.get("name") or "").strip()
    if not name:
        errors.append("Name is required")
    elif len(name) > 100:
        errors.append("Name must be 100 characters or fewer")

    price = data.get("price")
    if isinstance(price, bool) or not isinstance(price, (int, float)):
        errors.append("Price must be a number")
    elif price < 0:
        errors.append("Price cannot be negative")

    stock = data.get("stock", 0)
    if isinstance(stock, bool) or not isinstance(stock, int):
        errors.append("Stock must be a whole number")
    elif stock < 0:
        errors.append("Stock cannot be negative")

    if errors:
        return None, errors

    return {
        "name": name,
        "description": str(data.get("description") or "").strip(),
        "price": float(price),
        "stock": stock,
        "category": str(data.get("category") or "").strip() or None,
        "image_url": str(data.get("image_url") or "").strip() or None,
    }, []


def parse_quantity(value, default=None):
    """Returns a valid whole number >= 1, or None if invalid."""
    if value is None:
        value = default
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        return None
    return value


def get_cart_data(conn, user_id):
    rows = conn.execute(
        """
        SELECT p.id AS product_id, p.name, p.price, p.stock, c.quantity
        FROM cart_items c
        JOIN products p ON p.id = c.product_id
        WHERE c.user_id = ?
        ORDER BY c.id
        """,
        (user_id,),
    ).fetchall()

    items = []
    total = 0
    for row in rows:
        line_total = round(row["price"] * row["quantity"], 2)
        total += line_total
        items.append({**dict(row), "line_total": line_total})

    return {
        "items": items,
        "total": round(total, 2),
        "count": sum(item["quantity"] for item in items),
    }


# ---------- Pages ----------

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/cart")
def cart_page():
    return render_template("cart.html")


@app.route("/login")
def login_page():
    return render_template("login.html")

@app.route("/register")
def register_page():
    return render_template("register.html")


@app.route("/orders")
def orders_page():
    return render_template("orders.html")

# ---------- Auth ----------

@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()

    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid email or password"}), 401

    session["user_id"] = user["id"]
    session["role"] = user["role"]
    return jsonify({"message": "Logged in", "role": user["role"]})


@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logged out"})


@app.route("/api/me", methods=["GET"])
def me():
    if "user_id" not in session:
        return jsonify({"logged_in": False})
    conn = get_db()
    user = conn.execute(
        "SELECT name, role FROM users WHERE id = ?", (session["user_id"],)
    ).fetchone()
    conn.close()
    if not user:
        session.clear()
        return jsonify({"logged_in": False})
    return jsonify({"logged_in": True, "name": user["name"], "role": user["role"]})


# ---------- Products ----------

@app.route("/api/products", methods=["GET"])
def get_products():
    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()

    query = "SELECT * FROM products WHERE 1=1"
    params = []

    if search:
        query += " AND name LIKE ?"
        params.append(f"%{search}%")
    if category:
        query += " AND category = ?"
        params.append(category)

    query += " ORDER BY id"

    conn = get_db()
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return jsonify([dict(row) for row in rows])


@app.route("/api/categories", methods=["GET"])
def get_categories():
    conn = get_db()
    rows = conn.execute(
        "SELECT DISTINCT category FROM products "
        "WHERE category IS NOT NULL ORDER BY category"
    ).fetchall()
    conn.close()
    return jsonify([row["category"] for row in rows])


@app.route("/api/products/<int:product_id>", methods=["GET"])
def get_product(product_id):
    conn = get_db()
    product = find_product(conn, product_id)
    conn.close()
    if not product:
        return jsonify({"error": "Product not found"}), 404
    return jsonify(dict(product))


@app.route("/api/products", methods=["POST"])
@admin_required
def create_product():
    data, errors = validate_product(request.get_json(silent=True))
    if errors:
        return jsonify({"errors": errors}), 400

    conn = get_db()
    cur = conn.execute(
        "INSERT INTO products (name, description, price, stock, category, image_url) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (data["name"], data["description"], data["price"],
         data["stock"], data["category"], data["image_url"]),
    )
    conn.commit()
    product = find_product(conn, cur.lastrowid)
    conn.close()
    return jsonify(dict(product)), 201


@app.route("/api/products/<int:product_id>", methods=["PUT"])
@admin_required
def update_product(product_id):
    conn = get_db()
    if not find_product(conn, product_id):
        conn.close()
        return jsonify({"error": "Product not found"}), 404

    data, errors = validate_product(request.get_json(silent=True))
    if errors:
        conn.close()
        return jsonify({"errors": errors}), 400

    conn.execute(
        "UPDATE products SET name=?, description=?, price=?, stock=?, "
        "category=?, image_url=? WHERE id=?",
        (data["name"], data["description"], data["price"], data["stock"],
         data["category"], data["image_url"], product_id),
    )
    conn.commit()
    product = find_product(conn, product_id)
    conn.close()
    return jsonify(dict(product))


@app.route("/api/products/<int:product_id>", methods=["DELETE"])
@admin_required
def delete_product(product_id):
    conn = get_db()
    if not find_product(conn, product_id):
        conn.close()
        return jsonify({"error": "Product not found"}), 404

    try:
        conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({
            "error": "Product is in a cart or an order and cannot be deleted"
        }), 409
    conn.close()
    return jsonify({"message": "Product deleted"})


# ---------- Cart ----------

@app.route("/api/cart", methods=["GET"])
@login_required
def view_cart():
    conn = get_db()
    cart = get_cart_data(conn, session["user_id"])
    conn.close()
    return jsonify(cart)


@app.route("/api/cart", methods=["POST"])
@login_required
def add_to_cart():
    data = request.get_json(silent=True) or {}
    product_id = data.get("product_id")
    quantity = parse_quantity(data.get("quantity"), default=1)

    if isinstance(product_id, bool) or not isinstance(product_id, int):
        return jsonify({"error": "product_id must be a whole number"}), 400
    if quantity is None:
        return jsonify({"error": "Quantity must be a whole number, at least 1"}), 400

    conn = get_db()
    product = find_product(conn, product_id)
    if not product:
        conn.close()
        return jsonify({"error": "Product not found"}), 404

    user_id = session["user_id"]
    existing = conn.execute(
        "SELECT quantity FROM cart_items WHERE user_id = ? AND product_id = ?",
        (user_id, product_id),
    ).fetchone()

    new_quantity = quantity + (existing["quantity"] if existing else 0)
    if new_quantity > product["stock"]:
        conn.close()
        return jsonify({"error": f"Only {product['stock']} in stock"}), 400

    if existing:
        conn.execute(
            "UPDATE cart_items SET quantity = ? WHERE user_id = ? AND product_id = ?",
            (new_quantity, user_id, product_id),
        )
    else:
        conn.execute(
            "INSERT INTO cart_items (user_id, product_id, quantity) VALUES (?, ?, ?)",
            (user_id, product_id, quantity),
        )
    conn.commit()
    cart = get_cart_data(conn, user_id)
    conn.close()
    return jsonify(cart)


@app.route("/api/cart/<int:product_id>", methods=["PUT"])
@login_required
def update_cart_item(product_id):
    data = request.get_json(silent=True) or {}
    quantity = parse_quantity(data.get("quantity"))
    if quantity is None:
        return jsonify({"error": "Quantity must be a whole number, at least 1"}), 400

    conn = get_db()
    user_id = session["user_id"]
    item = conn.execute(
        "SELECT 1 FROM cart_items WHERE user_id = ? AND product_id = ?",
        (user_id, product_id),
    ).fetchone()
    if not item:
        conn.close()
        return jsonify({"error": "Item not in cart"}), 404

    product = find_product(conn, product_id)
    if quantity > product["stock"]:
        conn.close()
        return jsonify({"error": f"Only {product['stock']} in stock"}), 400

    conn.execute(
        "UPDATE cart_items SET quantity = ? WHERE user_id = ? AND product_id = ?",
        (quantity, user_id, product_id),
    )
    conn.commit()
    cart = get_cart_data(conn, user_id)
    conn.close()
    return jsonify(cart)


@app.route("/api/cart/<int:product_id>", methods=["DELETE"])
@login_required
def remove_cart_item(product_id):
    conn = get_db()
    user_id = session["user_id"]
    cur = conn.execute(
        "DELETE FROM cart_items WHERE user_id = ? AND product_id = ?",
        (user_id, product_id),
    )
    conn.commit()
    if cur.rowcount == 0:
        conn.close()
        return jsonify({"error": "Item not in cart"}), 404
    cart = get_cart_data(conn, user_id)
    conn.close()
    return jsonify(cart)

# ---------- Accounts ----------

@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name") or "").strip()
    email = str(data.get("email") or "").strip().lower()
    password = str(data.get("password") or "")

    errors = []
    if not name:
        errors.append("Name is required")
    elif len(name) > 100:
        errors.append("Name must be 100 characters or fewer")
    if not EMAIL_RE.match(email):
        errors.append("Enter a valid email address")
    if len(password) < 6:
        errors.append("Password must be at least 6 characters")
    if errors:
        return jsonify({"errors": errors}), 400

    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, role) "
            "VALUES (?, ?, ?, 'customer')",
            (name, email, generate_password_hash(password)),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"errors": ["An account with this email already exists"]}), 409
    user_id = cur.lastrowid
    conn.close()

    session.clear()
    session["user_id"] = user_id
    session["role"] = "customer"
    return jsonify({"message": "Account created", "role": "customer"}), 201


# ---------- Orders ----------

@app.route("/api/checkout", methods=["POST"])
@login_required
def checkout():
    user_id = session["user_id"]
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")

        items = conn.execute(
            """
            SELECT p.id AS product_id, p.name, p.price, p.stock, c.quantity
            FROM cart_items c
            JOIN products p ON p.id = c.product_id
            WHERE c.user_id = ?
            """,
            (user_id,),
        ).fetchall()

        if not items:
            conn.rollback()
            return jsonify({"error": "Your cart is empty"}), 400

        problems = [
            f"{i['name']}: only {i['stock']} in stock"
            for i in items if i["quantity"] > i["stock"]
        ]
        if problems:
            conn.rollback()
            return jsonify({"error": "Some items are not available",
                            "details": problems}), 409

        total = round(sum(i["price"] * i["quantity"] for i in items), 2)
        cur = conn.execute(
            "INSERT INTO orders (user_id, total) VALUES (?, ?)", (user_id, total)
        )
        order_id = cur.lastrowid

        for i in items:
            conn.execute(
                "INSERT INTO order_items (order_id, product_id, quantity, price_at_purchase) "
                "VALUES (?, ?, ?, ?)",
                (order_id, i["product_id"], i["quantity"], i["price"]),
            )
            conn.execute(
                "UPDATE products SET stock = stock - ? WHERE id = ?",
                (i["quantity"], i["product_id"]),
            )

        conn.execute("DELETE FROM cart_items WHERE user_id = ?", (user_id,))
        conn.commit()
        return jsonify({"message": "Order placed", "order_id": order_id,
                        "total": total}), 201
    except Exception:
        conn.rollback()
        return jsonify({"error": "Could not place the order. Please try again."}), 500
    finally:
        conn.close()


@app.route("/api/orders", methods=["GET"])
@login_required
def my_orders():
    conn = get_db()
    orders = conn.execute(
        "SELECT id, total, status, created_at FROM orders "
        "WHERE user_id = ? ORDER BY id DESC",
        (session["user_id"],),
    ).fetchall()

    result = []
    for order in orders:
        items = conn.execute(
            """
            SELECT p.name, oi.quantity, oi.price_at_purchase
            FROM order_items oi
            JOIN products p ON p.id = oi.product_id
            WHERE oi.order_id = ?
            """,
            (order["id"],),
        ).fetchall()
        result.append({**dict(order), "items": [dict(i) for i in items]})
    conn.close()
    return jsonify(result)

# ---------- Admin ----------

ORDER_FLOW = {
    "placed": {"shipped", "cancelled"},
    "shipped": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}


@app.route("/admin")
def admin_page():
    return render_template("admin.html")


@app.route("/api/admin/orders", methods=["GET"])
@admin_required
def admin_orders():
    conn = get_db()
    orders = conn.execute(
        """
        SELECT o.id, o.total, o.status, o.created_at,
               u.name AS customer_name, u.email AS customer_email
        FROM orders o
        JOIN users u ON u.id = o.user_id
        ORDER BY o.id DESC
        """
    ).fetchall()

    result = []
    for order in orders:
        items = conn.execute(
            """
            SELECT p.name, oi.quantity, oi.price_at_purchase
            FROM order_items oi
            JOIN products p ON p.id = oi.product_id
            WHERE oi.order_id = ?
            """,
            (order["id"],),
        ).fetchall()
        result.append({**dict(order), "items": [dict(i) for i in items]})
    conn.close()
    return jsonify(result)


@app.route("/api/admin/orders/<int:order_id>/status", methods=["PUT"])
@admin_required
def update_order_status(order_id):
    data = request.get_json(silent=True) or {}
    new_status = str(data.get("status") or "").strip().lower()

    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")

        order = conn.execute(
            "SELECT id, status FROM orders WHERE id = ?", (order_id,)
        ).fetchone()
        if not order:
            conn.rollback()
            return jsonify({"error": "Order not found"}), 404

        if new_status not in ORDER_FLOW.get(order["status"], set()):
            conn.rollback()
            return jsonify({
                "error": f"Cannot change an order from '{order['status']}' to '{new_status}'"
            }), 400

        if new_status == "cancelled":
            items = conn.execute(
                "SELECT product_id, quantity FROM order_items WHERE order_id = ?",
                (order_id,),
            ).fetchall()
            for item in items:
                conn.execute(
                    "UPDATE products SET stock = stock + ? WHERE id = ?",
                    (item["quantity"], item["product_id"]),
                )

        conn.execute("UPDATE orders SET status = ? WHERE id = ?", (new_status, order_id))
        conn.commit()
        return jsonify({"message": f"Order #{order_id} is now {new_status}",
                        "status": new_status})
    except Exception:
        conn.rollback()
        return jsonify({"error": "Could not update the order"}), 500
    finally:
        conn.close()


@app.route("/api/admin/users", methods=["GET"])
@admin_required
def admin_users():
    conn = get_db()
    rows = conn.execute(
        """
        SELECT u.id, u.name, u.email, u.role, COUNT(o.id) AS order_count
        FROM users u
        LEFT JOIN orders o ON o.user_id = u.id
        GROUP BY u.id
        ORDER BY u.id
        """
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])
# ---------- Run (always the LAST thing in the file) ----------

if __name__ == "__main__":
    init_db()
    seed_products()
    seed_admin()
    app.run(debug=True)