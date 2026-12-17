const list = document.getElementById("orders-list");
const message = document.getElementById("message");

function formatDate(value) {
  return new Date(value.replace(" ", "T") + "Z").toLocaleString();
}

function renderOrders(orders) {
  list.innerHTML = "";

  if (orders.length === 0) {
    message.textContent = "You have no orders yet.";
    return;
  }

  orders.forEach((o) => {
    const rows = o.items
      .map(
        (i) => `
        <tr>
          <td>${escapeHtml(i.name)}</td>
          <td>${i.quantity}</td>
          <td>₹${i.price_at_purchase.toFixed(2)}</td>
          <td>₹${(i.quantity * i.price_at_purchase).toFixed(2)}</td>
        </tr>`
      )
      .join("");

    const div = document.createElement("div");
    div.className = "order";
    div.innerHTML = `
      <div class="order-head">
        <strong>Order #${o.id}</strong>
        <span>${formatDate(o.created_at)}</span>
        <span class="status">${escapeHtml(o.status)}</span>
      </div>
      <table>
        <thead><tr><th>Product</th><th>Qty</th><th>Price</th><th>Subtotal</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
      <p class="order-total">Total: ₹${o.total.toFixed(2)}</p>
    `;
    list.appendChild(div);
  });
}

async function loadOrders() {
  const { ok, status, data } = await api("/api/orders");
  if (status === 401) {
    window.location.href = "/login";
    return;
  }
  if (ok) renderOrders(data);
}

const placed = new URLSearchParams(window.location.search).get("placed");
if (placed && /^\d+$/.test(placed)) {
  message.textContent = `Thank you! Order #${placed} was placed successfully.`;
}

loadOrders();