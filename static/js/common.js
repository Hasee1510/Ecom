async function api(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  return { ok: res.ok, status: res.status, data };
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text ?? "";
  return div.innerHTML;
}

function errorText(data) {
  if (data.errors) return data.errors.join(". ");
  return data.error || "Something went wrong";
}

async function refreshCartCount() {
  const badge = document.getElementById("cart-count");
  if (!badge) return;
  const { ok, data } = await api("/api/cart");
  badge.textContent = ok && data.count > 0 ? ` (${data.count})` : "";
}

async function loadNav() {
  const nav = document.getElementById("nav");
  if (!nav) return;
  const { data } = await api("/api/me");

  let html = `<a href="/">Shop</a><a href="/cart">Cart<span id="cart-count"></span></a>`;
  if (data.logged_in) {
        const adminLink = data.role === "admin" ? `<a href="/admin">Admin</a>` : "";
        html += `${adminLink}<a href="/orders">My orders</a><span>Hi, ${escapeHtml(data.name)}</span><a href="#" id="logout">Logout</a>`;
  } else {
    html += `<a href="/login">Login</a><a href="/register">Register</a>`;
  }
  nav.innerHTML = html;

  if (data.logged_in) {
    document.getElementById("logout").addEventListener("click", async (e) => {
      e.preventDefault();
      await api("/api/logout", { method: "POST" });
      window.location.href = "/";
    });
    refreshCartCount();
  }
}

loadNav();  