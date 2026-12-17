const body = document.getElementById("cart-body");
const table = document.getElementById("cart-table");
const message = document.getElementById("message");
const totalCell = document.getElementById("cart-total");
const checkoutBtn = document.getElementById("checkout-btn");

function renderCart(cart) {
  body.innerHTML = "";

  if (cart.items.length === 0) {
    table.hidden = true;
    checkoutBtn.hidden = true;
    message.textContent = "Your cart is empty.";
    return;
  }

  message.textContent = "";
  table.hidden = false;
  checkoutBtn.hidden = false;

  cart.items.forEach((item) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${escapeHtml(item.name)}</td>
      <td>₹${item.price.toFixed(2)}</td>
      <td><input type="number" min="1" max="${item.stock}"
                 value="${item.quantity}" data-id="${item.product_id}"></td>
      <td>₹${item.line_total.toFixed(2)}</td>
      <td><button data-remove="${item.product_id}">Remove</button></td>
    `;
    body.appendChild(tr);
  });

  totalCell.textContent = `₹${cart.total.toFixed(2)}`;
}

async function loadCart() {
  const { ok, status, data } = await api("/api/cart");
  if (status === 401) {
    window.location.href = "/login";
    return;
  }
  if (ok) renderCart(data);
}

body.addEventListener("change", async (e) => {
  if (!e.target.matches("input[type=number]")) return;

  const { ok, data } = await api(`/api/cart/${e.target.dataset.id}`, {
    method: "PUT",
    body: JSON.stringify({ quantity: Number(e.target.value) }),
  });

  if (ok) {
    renderCart(data);
    refreshCartCount();
  } else {
    await loadCart();
    message.textContent = errorText(data);
  }
});

body.addEventListener("click", async (e) => {
  const id = e.target.dataset.remove;
  if (!id) return;

  const { ok, data } = await api(`/api/cart/${id}`, { method: "DELETE" });
  if (ok) {
    renderCart(data);
    refreshCartCount();
  }
});

checkoutBtn.addEventListener("click", async () => {
  checkoutBtn.disabled = true;
  const { ok, data } = await api("/api/checkout", { method: "POST" });

  if (ok) {
    window.location.href = `/orders?placed=${data.order_id}`;
    return;
  }

  checkoutBtn.disabled = false;
  await loadCart();
  message.textContent =
    errorText(data) + (data.details ? ": " + data.details.join("; ") : "");
});

loadCart();