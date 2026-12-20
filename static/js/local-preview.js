// VS Code Live Server serves static files only. Keep local forms and cookies
// on the same origin as the combined FastAPI site.
if (location.port === "5500" && ["localhost", "127.0.0.1"].includes(location.hostname)) {
  const page = location.pathname.split("/").pop();
  const path = page === "index.html" || !page ? "/" : "/app/" + page;
  location.replace("http://127.0.0.1:8010" + path + location.hash);
}
