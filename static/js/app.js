const grid = document.getElementById("product-grid");
const searchInput = document.getElementById("search");
const categorySelect = document.getElementById("category");
const message = document.getElementById("message");


async function addToCart(productId) {
  message.textContent = "Adding product to cart...";

  try {
    const { ok, status, data } = await api("/api/cart", {
      method: "POST",
      body: JSON.stringify({
        product_id: productId,
        quantity: 1
      }),
    });

    if (status === 401) {
      window.location.href = "/login";
      return;
    }

    message.textContent = ok
      ? "✓ Product added to your cart!"
      : (data.error || "Could not add product to cart.");

    if (ok) refreshCartCount();

  } catch (error) {
    message.textContent = "Something went wrong. Please try again.";
  }
}


function renderProducts(products) {
  grid.innerHTML = "";
  message.textContent = products.length ? "" : "No products found.";

  products.forEach((p) => {
    const image = p.image_url
      ? `<img src="${escapeHtml(p.image_url)}" alt="${escapeHtml(p.name)}">`
      : `<div class="img">No image</div>`;
    const stockText = p.stock > 0 ? `${p.stock} in stock` : "Out of stock";
    const stockClass = p.stock > 10 ? "stock" : "stock low";

    const card = document.createElement("div");
    card.className = "card";
    card.innerHTML = `
      ${image}
      <span class="category">${escapeHtml(p.category)}</span>
      <h3>${escapeHtml(p.name)}</h3>
      <p>${escapeHtml(p.description)}</p>
      <span class="price">₹${p.price.toFixed(2)}</span>
      <span class="${stockClass}">${stockText}</span>
      <button class="add-btn" ${p.stock === 0 ? "disabled" : ""}>Add to cart</button>
    `;
    card.querySelector(".add-btn").addEventListener("click", () => addToCart(p.id));
    grid.appendChild(card);
  });
}

async function loadProducts() {
  const params = new URLSearchParams();
  if (searchInput.value.trim()) params.set("search", searchInput.value.trim());
  if (categorySelect.value) params.set("category", categorySelect.value);

  try {
    const res = await fetch(`/api/products?${params.toString()}`);
    if (!res.ok) throw new Error("Server error");
    renderProducts(await res.json());
  } catch (err) {
    message.textContent = "Could not load products. Please try again.";
  }
}

async function loadCategories() {
  const res = await fetch("/api/categories");
  const categories = await res.json();
  categories.forEach((c) => {
    const option = document.createElement("option");
    option.value = c;
    option.textContent = c;
    categorySelect.appendChild(option);
  });
}

let timer;
searchInput.addEventListener("input", () => {
  clearTimeout(timer);
  timer = setTimeout(loadProducts, 300);
});
categorySelect.addEventListener("change", loadProducts);

loadCategories();
loadProducts();