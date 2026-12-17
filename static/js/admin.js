const message = document.getElementById("message");

const ORDER_FLOW = {
  placed: ["shipped", "cancelled"],
  shipped: ["delivered"],
  delivered: [],
  cancelled: [],
};

function showMessage(text, isError = false) {
  message.textContent = text;
  message.className = isError ? "error" : "success";
}

function formatDate(value) {
  return new Date(value.replace(" ", "T") + "Z").toLocaleString();
}

/* ---------- Tabs ---------- */

document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((b) =>
      b.classList.toggle("active", b === btn)
    );
    ["products", "orders", "users"].forEach((name) => {
      document.getElementById(`tab-${name}`).hidden = name !== btn.dataset.tab;
    });
    message.textContent = "";
    message.className = "";
    if (btn.dataset.tab === "orders") loadOrders();
    if (btn.dataset.tab === "users") loadUsers();
  });
});

/* ---------- Products ---------- */

const form = document.getElementById("product-form");
const productIdInput = document.getElementById("product-id");
const nameInput = document.getElementById("p-name");
const descInput = document.getElementById("p-description");
const priceInput = document.getElementById("p-price");
const stockInput = document.getElementById("p-stock");
const categoryInput = document.getElementById("p-category");
const imageInput = document.getElementById("p-image");
const formTitle = document.getElementById("form-title");
const saveBtn = document.getElementById("save-btn");
const cancelBtn = document.getElementById("cancel-btn");
const productsBody = document.getElementById("products-body");

let products = [];

function resetForm() {
  form.reset();
  productIdInput.value = "";
  formTitle.textContent = "Add product";
  saveBtn.textContent = "Add product";
  cancelBtn.hidden = true;
}

async function loadProducts() {
  const { ok, data } = await api("/api/products");
  if (!ok) return;
  products = data;

  productsBody.innerHTML = "";
  products.forEach((p) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${p.id}</td>
      <td>${escapeHtml(p.name)}</td>
      <td>${escapeHtml(p.category)}</td>
      <td>₹${p.price.toFixed(2)}</td>
      <td>${p.stock}</td>
      <td>
        <button data-edit="${p.id}">Edit</button>
        <button class="danger" data-delete="${p.id}">Delete</button>
      </td>
    `;
    productsBody.appendChild(tr);
  });
}

productsBody.addEventListener("click", async (e) => {
  const editId = e.target.dataset.edit;
  const deleteId = e.target.dataset.delete;

  if (editId) {
    const p = products.find((item) => item.id === Number(editId));
    if (!p) return;
    productIdInput.value = p.id;
    nameInput.value = p.name;
    descInput.value = p.description || "";
    priceInput.value = p.price;
    stockInput.value = p.stock;
    categoryInput.value = p.category || "";
    imageInput.value = p.image_url || "";
    formTitle.textContent = `Edit product #${p.id}`;
    saveBtn.textContent = "Save changes";
    cancelBtn.hidden = false;
    form.scrollIntoView({ behavior: "smooth" });
  }

  if (deleteId) {
    const p = products.find((item) => item.id === Number(deleteId));
    if (!p || !confirm(`Delete "${p.name}"?`)) return;

    const { ok, data } = await api(`/api/products/${deleteId}`, { method: "DELETE" });
    if (ok) {
      showMessage(`"${p.name}" deleted.`);
      loadProducts();
    } else {
      showMessage(errorText(data), true);
    }
  }
});

cancelBtn.addEventListener("click", resetForm);

form.addEventListener("submit", async (e) => {
  e.preventDefault();

  const body = {
    name: nameInput.value,
    description: descInput.value,
    price: Number(priceInput.value),
    stock: Number(stockInput.value),
    category: categoryInput.value,
    image_url: imageInput.value,
  };

  const id = productIdInput.value;
  const { ok, data } = await api(id ? `/api/products/${id}` : "/api/products", {
    method: id ? "PUT" : "POST",
    body: JSON.stringify(body),
  });

  if (ok) {
    showMessage(id ? "Product updated." : "Product added.");
    resetForm();
    loadProducts();
  } else {
    showMessage(errorText(data), true);
  }
});

/* ---------- Orders ---------- */

const ordersAdmin = document.getElementById("orders-admin");

async function loadOrders() {
  const { ok, data } = await api("/api/admin/orders");
  if (!ok) {
    showMessage(errorText(data), true);
    return;
  }

  ordersAdmin.innerHTML = "";
  if (data.length === 0) {
    ordersAdmin.textContent = "No orders yet.";
    return;
  }

  data.forEach((o) => {
    const next = ORDER_FLOW[o.status] || [];
    const options = [o.status, ...next]
      .map((s) => `<option value="${s}">${s}</option>`)
      .join("");
    const select = next.length
      ? `<select data-order="${o.id}">${options}</select>`
      : "";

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
        <span>${escapeHtml(o.customer_name)} (${escapeHtml(o.customer_email)})</span>
        <span>${formatDate(o.created_at)}</span>
        <span class="status ${o.status}">${o.status}</span>
        ${select}
      </div>
      <table>
        <thead><tr><th>Product</th><th>Qty</th><th>Price</th><th>Subtotal</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
      <p class="order-total">Total: ₹${o.total.toFixed(2)}</p>
    `;
    ordersAdmin.appendChild(div);
  });
}

ordersAdmin.addEventListener("change", async (e) => {
  if (!e.target.matches("select[data-order]")) return;

  const orderId = e.target.dataset.order;
  const status = e.target.value;

  if (status === "cancelled" && !confirm(`Cancel order #${orderId}? Stock will be restored.`)) {
    loadOrders();
    return;
  }

  const { ok, data } = await api(`/api/admin/orders/${orderId}/status`, {
    method: "PUT",
    body: JSON.stringify({ status }),
  });

  await loadOrders();
  if (ok) {
    showMessage(status === "cancelled"
      ? `Order #${orderId} cancelled and stock restored.`
      : data.message);
    loadProducts();
  } else {
    showMessage(errorText(data), true);
  }
});

/* ---------- Users ---------- */

async function loadUsers() {
  const { ok, data } = await api("/api/admin/users");
  const body = document.getElementById("users-body");
  if (!ok) {
    showMessage(errorText(data), true);
    return;
  }
  body.innerHTML = "";
  data.forEach((u) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${u.id}</td>
      <td>${escapeHtml(u.name)}</td>
      <td>${escapeHtml(u.email)}</td>
      <td>${escapeHtml(u.role)}</td>
      <td>${u.order_count}</td>
    `;
    body.appendChild(tr);
  });
}

/* ---------- Start ---------- */

async function init() {
  const { data } = await api("/api/me");
  if (!data.logged_in) {
    window.location.href = "/login";
    return;
  }
  if (data.role !== "admin") {
    window.location.href = "/";
    return;
  }
  loadProducts();
}

init();