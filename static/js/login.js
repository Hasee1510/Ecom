document.getElementById("login-form").addEventListener("submit", async (e) => {
  e.preventDefault();

  const { ok, data } = await api("/api/login", {
    method: "POST",
    body: JSON.stringify({
      email: document.getElementById("email").value,
      password: document.getElementById("password").value,
    }),
  });

  if (ok) {
    window.location.href = "/";
  } else {
    document.getElementById("message").textContent = data.error;
  }
});