const form = document.getElementById("auth-form");
const alertBox = document.getElementById("alert");
const mode = document.body.dataset.page;

renderNav();

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  showAlert(alertBox, "");
  const submit = form.querySelector("button[type=submit]");
  submit.disabled = true;
  const payload = Object.fromEntries(new FormData(form).entries());
  try {
    if (mode === "register") {
      const created = await api.register(payload);
      sessionStorage.setItem("lf_otp_email", payload.email);
      if (created.demo_otp) {
        sessionStorage.setItem("lf_otp_code", created.demo_otp);
      } else {
        sessionStorage.removeItem("lf_otp_code");
      }
      location.href = `/verify.html?email=${encodeURIComponent(payload.email)}`;
      return;
    }
    if (mode === "verify") {
      await api.verifyOtp({
        email: payload.email,
        otp: payload.otp.trim(),
      });
      location.href = `/login.html?email=${encodeURIComponent(payload.email)}`;
      return;
    }
    const session = await api.login(payload);
    api.saveSession(session.access_token, session.user);
    const next = new URLSearchParams(location.search).get("next");
    location.href = next && next.startsWith("/") ? next : "/index.html";
  } catch (error) {
    showAlert(alertBox, error.message);
    submit.disabled = false;
  }
});
