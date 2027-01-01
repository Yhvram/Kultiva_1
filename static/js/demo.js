const zones = document.querySelectorAll(".field-map button");
function updateDemo() {
  const locale = document.documentElement.lang + "-IN";
  const dates = new Intl.DateTimeFormat(locale, {
    day: "2-digit", month: "short", year: "numeric", timeZone: "UTC"
  });
  for (const stamp of document.querySelectorAll("#reports time")) {
    stamp.textContent = dates.format(new Date(stamp.dateTime));
  }
  const duration = new Intl.NumberFormat(locale, {style: "unit", unit: "hour", unitDisplay: "long"});
  const hour = new Date().getHours();
  document.querySelector("#greeting").textContent = translate(hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening");
  const selected = [...zones].findIndex(button => button.getAttribute("aria-pressed") === "true");
  document.querySelector("#reading").textContent = translate("{zone} · {duration} estimated")
    .replace("{zone}", zones[selected].textContent)
    .replace("{duration}", duration.format([2, 1, 0][selected]));
}
for (const zone of zones) zone.onclick = () => {
  for (const button of zones) button.setAttribute("aria-pressed", String(button === zone));
  updateDemo();
};
window.addEventListener("kultiva-settings", updateDemo);
updateDemo();

async function openAssignedFields() {
  try {
    const session = await fetch("/api/v1/auth/me", {cache:"no-store"});
    if (!session.ok || (await session.json()).role !== "farmer") return;
    const response = await fetch("/api/v1/farms", {cache:"no-store"});
    if (response.ok && (await response.json()).length) location.replace("/app/workspace.html#directory");
  } catch { /* The public demo remains available offline. */ }
}
window.addEventListener("pageshow", openAssignedFields);
