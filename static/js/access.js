const el = id => document.getElementById(id);
const fragment = new URLSearchParams(location.hash.slice(1));
const purpose = fragment.has("verify") ? "verify" : "reset";
const token = fragment.get(purpose);
if (location.hash) history.replaceState(null, "", location.pathname);
const code = !token && new URLSearchParams(location.search).has("code");
const form = el(token ? "complete" : code ? "email-code" : "request");
form.hidden = false;
if (code) {
  try {
    form.elements.email.value = sessionStorage.getItem("kultiva.verifyEmail") || "";

  } catch {}
  if (form.elements.email.value) form.elements.code.focus();
}
if (!token && new URLSearchParams(location.search).has("verify")) form.elements.purpose.value = "verify";
const verify = purpose === "verify";
el("existing").closest(".password-box").hidden = !verify;
el("existing").querySelector("input").disabled = !verify;
el("verify-action").hidden = !verify;
el("new-fields").hidden = el("reset-action").hidden = verify;
for (const input of el("new-fields").querySelectorAll("input")) input.disabled = verify;
el("again").hidden = !token;
const feedback = el("feedback");
form.onsubmit = async event => {
  event.preventDefault();
  const button = form.querySelector(".button-primary");
  const data = Object.fromEntries(new FormData(form));
  button.disabled = true;
  feedback.classList.remove("error");
  feedback.textContent = translate("Saving…");
  try {
    if (token && !verify && data.password !== data.confirm) throw new Error("Passwords do not match.");
    const payload = token ? {token, purpose, password: verify ? data.current : data.password} : data;
    const response = await fetch("/api/v1/auth/" + (token ? "complete-link" : code ? "verify-email" : "request-link"), {
      method: "POST", headers: {"Content-Type":"application/json"}, credentials:"omit",
      body: JSON.stringify(payload), signal: AbortSignal.timeout?.(90000)
    });
    const result = await response.json().catch(() => null);
    if (!response.ok || !result?.message) {
      throw new Error(typeof result?.detail === "string" ? result.detail : "Check your details and try again.");
    }
    if (!token && data.purpose === "verify") {
      try { sessionStorage.setItem("kultiva.verifyEmail", data.email); } catch {}
      location.replace("access.html?code");
      return;
    }
    if (code) { try { sessionStorage.removeItem("kultiva.verifyEmail"); } catch {} }
    form.reset();
    form.hidden = true;
    el("again").hidden = Boolean(token || code);
    el("continue").hidden = false;
    feedback.textContent = translate(result.message);
    if (token && !verify && window.BroadcastChannel) {
      new BroadcastChannel("terratwin-auth").postMessage("changed");
    }
  } catch (error) {
    feedback.classList.add("error");
    feedback.textContent = translate(error.name === "Error" ? error.message : "Connection failed. Please retry.");
  } finally {
    button.disabled = false;
    feedback.focus();
  }
};

// Opening the emailed link in the request tab can be a fragment-only navigation.
window.addEventListener("hashchange", () => {
  if (location.hash) location.reload();
});
window.addEventListener("pageshow", event => {
  if (event.persisted) location.reload();
});
