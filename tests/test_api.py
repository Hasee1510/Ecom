import os
import sys
import tempfile
import unittest

# Make "import app" and "import database" work from inside the tests folder
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import database
from app import app as flask_app

ADMIN = {"email": "admin@shop.com", "password": "admin123"}


class ShopTestCase(unittest.TestCase):
    """Base class: every test gets a fresh database and fresh 'browsers'."""

    def setUp(self):
        fd, self.db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.original_db = database.DB_NAME
        database.DB_NAME = self.db_path

        database.init_db()
        database.seed_products()
        database.seed_admin()
        flask_app.config["TESTING"] = True

        self.anon = flask_app.test_client()       # logged-out visitor
        self.admin = flask_app.test_client()      # admin
        self.customer = flask_app.test_client()   # customer

        self.admin.post("/api/login", json=ADMIN)
        self.customer.post("/api/register", json={
            "name": "Test Customer",
            "email": "test@example.com",
            "password": "secret123",
        })

    def tearDown(self):
        database.DB_NAME = self.original_db
        os.remove(self.db_path)

    # ----- helpers -----

    def stock(self, product_id):
        return self.anon.get(f"/api/products/{product_id}").get_json()["stock"]

    def add_to_cart(self, client, product_id, quantity=1):
        return client.post("/api/cart", json={
            "product_id": product_id,
            "quantity": quantity,
        })

    def place_order(self, product_id=3, quantity=2):
        self.add_to_cart(self.customer, product_id, quantity)
        return self.customer.post("/api/checkout").get_json()["order_id"]


# ======================================================================
# Products
# ======================================================================

class ProductTests(ShopTestCase):

    def test_lists_seeded_products(self):
        res = self.anon.get("/api/products")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.get_json()), 8)

    def test_search_and_category_filter(self):
        self.assertEqual(len(self.anon.get("/api/products?search=pen").get_json()), 1)
        self.assertEqual(len(self.anon.get("/api/products?category=Home").get_json()), 2)

    def test_missing_product_returns_404(self):
        self.assertEqual(self.anon.get("/api/products/999").status_code, 404)

    def test_only_admin_can_create(self):
        payload = {"name": "Test Item", "price": 150, "stock": 5}
        self.assertEqual(self.anon.post("/api/products", json=payload).status_code, 401)
        self.assertEqual(self.customer.post("/api/products", json=payload).status_code, 403)

        res = self.admin.post("/api/products", json=payload)
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.get_json()["name"], "Test Item")

    def test_create_validation(self):
        res = self.admin.post("/api/products", json={"name": "", "price": -5})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(len(res.get_json()["errors"]), 2)

    def test_update_product(self):
        payload = {"name": "Wireless Mouse v2", "price": 650, "stock": 20}
        res = self.admin.put("/api/products/1", json=payload)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["price"], 650.0)
        self.assertEqual(self.admin.put("/api/products/999", json=payload).status_code, 404)

    def test_delete_product(self):
        self.assertEqual(self.admin.delete("/api/products/8").status_code, 200)
        self.assertEqual(self.anon.get("/api/products/8").status_code, 404)

    def test_cannot_delete_product_used_in_an_order(self):
        self.place_order(product_id=1, quantity=1)
        self.assertEqual(self.admin.delete("/api/products/1").status_code, 409)


# ======================================================================
# Accounts
# ======================================================================

class AccountTests(ShopTestCase):

    def test_register_logs_the_user_in(self):
        me = self.customer.get("/api/me").get_json()
        self.assertTrue(me["logged_in"])
        self.assertEqual(me["name"], "Test Customer")
        self.assertEqual(me["role"], "customer")

    def test_duplicate_email_is_rejected(self):
        res = self.anon.post("/api/register", json={
            "name": "Other", "email": "TEST@example.com", "password": "secret123",
        })
        self.assertEqual(res.status_code, 409)

    def test_registration_validation(self):
        res = self.anon.post("/api/register", json={
            "name": "", "email": "not-an-email", "password": "123",
        })
        self.assertEqual(res.status_code, 400)
        self.assertEqual(len(res.get_json()["errors"]), 3)

    def test_cannot_register_as_admin(self):
        client = flask_app.test_client()
        client.post("/api/register", json={
            "name": "Sneaky", "email": "sneaky@example.com",
            "password": "secret123", "role": "admin",
        })
        self.assertEqual(client.get("/api/me").get_json()["role"], "customer")

    def test_login_and_logout(self):
        client = flask_app.test_client()
        bad = client.post("/api/login",
                          json={"email": "test@example.com", "password": "wrong"})
        self.assertEqual(bad.status_code, 401)

        good = client.post("/api/login",
                           json={"email": "test@example.com", "password": "secret123"})
        self.assertEqual(good.status_code, 200)

        client.post("/api/logout")
        self.assertFalse(client.get("/api/me").get_json()["logged_in"])

    def test_passwords_are_stored_hashed(self):
        conn = database.get_db()
        row = conn.execute(
            "SELECT password_hash FROM users WHERE email = ?", ("test@example.com",)
        ).fetchone()
        conn.close()
        self.assertNotEqual(row["password_hash"], "secret123")


# ======================================================================
# Cart
# ======================================================================

class CartTests(ShopTestCase):

    def test_cart_requires_login(self):
        self.assertEqual(self.anon.get("/api/cart").status_code, 401)

    def test_adding_unknown_product_returns_404(self):
        self.assertEqual(self.add_to_cart(self.customer, 999).status_code, 404)

    def test_add_same_product_twice_merges_quantity(self):
        self.add_to_cart(self.customer, 1, 2)
        cart = self.add_to_cart(self.customer, 1, 1).get_json()
        self.assertEqual(len(cart["items"]), 1)
        self.assertEqual(cart["items"][0]["quantity"], 3)
        self.assertEqual(cart["total"], 599 * 3)

    def test_cannot_add_more_than_stock(self):
        # the Mechanical Keyboard has only 10 in stock
        self.assertEqual(self.add_to_cart(self.customer, 2, 11).status_code, 400)

    def test_invalid_quantity_is_rejected(self):
        self.assertEqual(self.add_to_cart(self.customer, 1, 0).status_code, 400)
        self.assertEqual(self.add_to_cart(self.customer, 1, -2).status_code, 400)

    def test_update_and_remove_item(self):
        self.add_to_cart(self.customer, 1, 1)
        res = self.customer.put("/api/cart/1", json={"quantity": 4})
        self.assertEqual(res.get_json()["count"], 4)

        res = self.customer.delete("/api/cart/1")
        self.assertEqual(res.get_json()["items"], [])
        self.assertEqual(self.customer.delete("/api/cart/1").status_code, 404)

    def test_each_user_has_their_own_cart(self):
        self.add_to_cart(self.customer, 1, 2)
        self.assertEqual(self.admin.get("/api/cart").get_json()["count"], 0)


# ======================================================================
# Checkout and orders
# ======================================================================

class CheckoutTests(ShopTestCase):

    def test_empty_cart_cannot_checkout(self):
        self.assertEqual(self.customer.post("/api/checkout").status_code, 400)

    def test_checkout_creates_order_reduces_stock_and_clears_cart(self):
        self.add_to_cart(self.customer, 1, 2)   # Wireless Mouse x2
        self.add_to_cart(self.customer, 6, 1)   # Desk Lamp x1

        res = self.customer.post("/api/checkout")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.get_json()["total"], 599 * 2 + 899)

        self.assertEqual(self.stock(1), 23)
        self.assertEqual(self.stock(6), 14)
        self.assertEqual(self.customer.get("/api/cart").get_json()["count"], 0)

        orders = self.customer.get("/api/orders").get_json()
        self.assertEqual(len(orders), 1)
        self.assertEqual(orders[0]["status"], "placed")
        self.assertEqual(len(orders[0]["items"]), 2)

    def test_old_orders_keep_their_original_price(self):
        self.place_order(product_id=1, quantity=1)
        self.admin.put("/api/products/1",
                       json={"name": "Wireless Mouse", "price": 999, "stock": 24})

        order = self.customer.get("/api/orders").get_json()[0]
        self.assertEqual(order["items"][0]["price_at_purchase"], 599.0)
        self.assertEqual(order["total"], 599.0)

    def test_checkout_fails_if_stock_ran_out(self):
        self.add_to_cart(self.customer, 2, 5)
        # meanwhile the admin lowers the stock below what is in the cart
        self.admin.put("/api/products/2",
                       json={"name": "Mechanical Keyboard", "price": 2499, "stock": 3})

        res = self.customer.post("/api/checkout")
        self.assertEqual(res.status_code, 409)
        # nothing changed: no order, cart intact, stock untouched
        self.assertEqual(self.customer.get("/api/orders").get_json(), [])
        self.assertEqual(self.customer.get("/api/cart").get_json()["count"], 5)
        self.assertEqual(self.stock(2), 3)

    def test_customers_only_see_their_own_orders(self):
        self.place_order(product_id=1, quantity=1)
        self.assertEqual(self.admin.get("/api/orders").get_json(), [])


# ======================================================================
# Admin: orders and users
# ======================================================================

class AdminTests(ShopTestCase):

    def test_customers_cannot_use_admin_endpoints(self):
        self.assertEqual(self.anon.get("/api/admin/orders").status_code, 401)
        self.assertEqual(self.customer.get("/api/admin/orders").status_code, 403)
        self.assertEqual(self.customer.get("/api/admin/users").status_code, 403)

    def test_admin_sees_all_orders_with_customer_details(self):
        order_id = self.place_order()
        orders = self.admin.get("/api/admin/orders").get_json()
        self.assertEqual(orders[0]["id"], order_id)
        self.assertEqual(orders[0]["customer_email"], "test@example.com")

    def test_status_moves_forward_only(self):
        url = f"/api/admin/orders/{self.place_order()}/status"
        self.assertEqual(self.admin.put(url, json={"status": "delivered"}).status_code, 400)
        self.assertEqual(self.admin.put(url, json={"status": "shipped"}).status_code, 200)
        self.assertEqual(self.admin.put(url, json={"status": "cancelled"}).status_code, 400)
        self.assertEqual(self.admin.put(url, json={"status": "delivered"}).status_code, 200)
        self.assertEqual(self.admin.put(url, json={"status": "placed"}).status_code, 400)

    def test_cancelling_restores_stock(self):
        order_id = self.place_order(product_id=3, quantity=2)
        self.assertEqual(self.stock(3), 78)

        res = self.admin.put(f"/api/admin/orders/{order_id}/status",
                             json={"status": "cancelled"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.stock(3), 80)

    def test_unknown_order_returns_404(self):
        res = self.admin.put("/api/admin/orders/999/status", json={"status": "shipped"})
        self.assertEqual(res.status_code, 404)

    def test_user_list_never_exposes_passwords(self):
        users = self.admin.get("/api/admin/users").get_json()
        self.assertEqual(len(users), 2)
        for user in users:
            self.assertNotIn("password_hash", user)


# ======================================================================
# The complete journey
# ======================================================================

class EndToEndTest(ShopTestCase):

    def test_full_shopping_workflow(self):
        shopper = flask_app.test_client()

        # 1. Register, log out, and log back in
        res = shopper.post("/api/register", json={
            "name": "Meera", "email": "meera@example.com", "password": "meera123",
        })
        self.assertEqual(res.status_code, 201)
        shopper.post("/api/logout")
        self.assertEqual(shopper.get("/api/cart").status_code, 401)
        res = shopper.post("/api/login",
                           json={"email": "meera@example.com", "password": "meera123"})
        self.assertEqual(res.status_code, 200)

        # 2. Browse: find a product by search
        found = shopper.get("/api/products?search=lamp").get_json()
        self.assertEqual(len(found), 1)
        lamp = found[0]

        # 3. Add to cart
        cart = self.add_to_cart(shopper, lamp["id"], 2).get_json()
        self.assertEqual(cart["total"], lamp["price"] * 2)

        # 4. Checkout
        res = shopper.post("/api/checkout")
        self.assertEqual(res.status_code, 201)
        order_id = res.get_json()["order_id"]
        self.assertEqual(self.stock(lamp["id"]), lamp["stock"] - 2)

        # 5. The customer sees the order
        orders = shopper.get("/api/orders").get_json()
        self.assertEqual(orders[0]["id"], order_id)
        self.assertEqual(orders[0]["status"], "placed")

        # 6. The admin ships it, then delivers it; the customer sees each change
        url = f"/api/admin/orders/{order_id}/status"
        self.assertEqual(self.admin.put(url, json={"status": "shipped"}).status_code, 200)
        self.assertEqual(shopper.get("/api/orders").get_json()[0]["status"], "shipped")
        self.assertEqual(self.admin.put(url, json={"status": "delivered"}).status_code, 200)
        self.assertEqual(shopper.get("/api/orders").get_json()[0]["status"], "delivered")

        # 7. The admin's user list shows the new customer with 1 order
        users = self.admin.get("/api/admin/users").get_json()
        meera = [u for u in users if u["email"] == "meera@example.com"][0]
        self.assertEqual(meera["order_count"], 1)


if __name__ == "__main__":
    unittest.main()