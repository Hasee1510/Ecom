document.getElementById("register-form").addEventListener("submit", async (e) => {
  e.preventDefault();

  const { ok, data } = await api("/api/register", {
    method: "POST",
    body: JSON.stringify({
      name: document.getElementById("name").value,
      email: document.getElementById("email").value,
      password: document.getElementById("password").value,
    }),
  });

  if (ok) {
    window.location.href = "/";
  } else {
    document.getElementById("message").textContent = errorText(data);
  }
});