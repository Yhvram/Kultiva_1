// VS Code Live Server serves static files only. Keep local forms and cookies
// on the same origin as the combined FastAPI site.
if (location.port === "5500" && ["localhost", "127.0.0.1"].includes(location.hostname)) {
  const page = location.pathname.split("/").pop();
  const path = page === "index.html" || !page ? "/" : "/app/" + page;
  let port = 8010;
  try {
    const value = Number(localStorage.getItem("kultiva.previewPort"));
    if (Number.isInteger(value) && value > 0 && value <= 65535 && value !== 5500) port = value;
  } catch {}
  // Keep the static preview open when the combined server is offline.
  const origin = "http://127.0.0.1:" + port;
  const probe = new Image();
  probe.onload = () => location.replace(origin + path + location.search + location.hash);
  probe.src = origin + "/static/fields.svg?t=" + Date.now();
}
