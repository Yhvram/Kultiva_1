const el = id => document.getElementById(id);
const csrf = () => document.cookie.split("; ").find(c => c.startsWith("tt_csrf="))?.slice(8);
const home = "/app/workspace.html";
const channel = "BroadcastChannel" in window ? new BroadcastChannel("terratwin-auth") : null;
let leaving = false;
const leave = () => {
  if (leaving) return;
  leaving = true;
  el("approval").close();
  el("proof").reset();
  el("console").replaceChildren();
  location.replace(home);
};
if (channel) channel.onmessage = leave;
window.addEventListener("pageshow", event => { if (event.persisted) location.reload(); });

async function api(path, body) {
  const response = await fetch("/api/v1/" + path, {
    method: body ? "POST" : "GET", credentials: "same-origin", cache: "no-store",
    headers: body ? {"Content-Type":"application/json", "X-CSRF-Token": csrf() || ""} : {},
    body: body ? JSON.stringify(body) : undefined, signal: AbortSignal.timeout?.(15000)
  });
  const data = await response.json().catch(() => null);
  if (response.status === 401 && path === "developer/status") leave();
  if (leaving) throw new Error("Signed out.");
  if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Request failed.");
  return data;
}

async function run(work) {
  if (leaving) return;
  el("status").textContent = "";
  try { await work(); }
  catch (error) {
    if (leaving) return;
    el("status").textContent = translate(error.message);
    el("status").scrollIntoView({block:"nearest"});
  }
}

let revision, farms = [], pending;
const flags = ["maintenance","registration","recommendations","inquiries"];
async function refresh(initial = false) {
  const status = await api("developer/status");
  const checks = await Promise.all(["/health","/health/ready"].map(async url => {
    try { return (await fetch(url, {cache:"no-store",signal:AbortSignal.timeout?.(8000)})).status; }
    catch { return "offline"; }
  }));
  if (leaving) return;
  const health = el("health");
  health.replaceChildren();
  for (const [title, value] of [
    ["API / readiness", checks.join(" / ")],
    ["Database", status.database + " · " + status.latency_ms + " ms"],
    ["Mode", status.controls.maintenance ? "Read only" : "Normal"],
    ["Plan directory", status.plans_available ? "Available" : "Unavailable"],
    ["Evaluation", status.evaluation_available ? "Imported file" : "Benchmark only"],
    ["Plan preferences", ["digital_twin","automation","none"].map(k => k.replace("_"," ") + " " + (status.subscriptions[k] || 0)).join(" · ")]
  ]) {
    const pair = document.createElement("div");
    const term = document.createElement("dt");
    const detail = document.createElement("dd");
    term.textContent = translate(title);
    detail.textContent = value;
    pair.append(term,detail);
    health.append(pair);
  }
  el("checked").textContent = new Date().toLocaleString();
  el("release").textContent = [status.environment, "v" + status.version, status.build].join(" · ");
  await searchStaff();
  if (initial) {
    revision = status.controls.revision;
    const form = el("policy");
    form.hidden = false;
    for (const flag of flags) form.elements[flag].checked = status.controls[flag];
    form.elements.model_version.value = status.controls.model_version || "";
    el("leads").hidden = !status.grants.includes("inquiries");
    el("farm-tools").hidden = !status.grants.includes("farms");
    if (!el("farm-tools").hidden) await loadFarms();
    if (!el("leads").hidden) await events("inquiries");
  }
}

function review(path, data, description) {
  pending = {path, data};
  el("description").textContent = description;
  el("approval").showModal();
}
el("cancel").onclick = () => el("approval").close();
el("approval").onclose = () => { el("proof").reset(); pending = null; };
el("proof").onsubmit = event => {
  event.preventDefault();
  const {path,data} = pending;
  const password = el("proof").elements.password.value;
  el("approval").close();
  run(async () => {
    await api("developer/" + path, {...data, password});
    if (path === "farms") el("create").reset();
    await refresh(true);

    await events("audit");
    el("status").textContent = translate("Changes saved.");
    el("status").scrollIntoView({block:"nearest"});
  });
};
el("policy").onsubmit = event => {
  event.preventDefault();
  const form = event.target.elements;
  const data = {revision, model_version:form.model_version.value.trim() || null};
  for (const flag of flags) data[flag] = form[flag].checked;
  review("controls", data, flags.map(key => key + " " + (data[key] ? "on" : "off")).join(" · ") +
    " · model " + (data.model_version || "any"));
};
async function loadFarms() {
  const selected = el("farm").value;
  const [list,people,admins] = await Promise.all([api("farms"),api("developer/farmers"),api("developer/monitors")]);
  farms = list;
  const option = item => new Option(item.name + " (#" + item.id + ")",item.id);
  el("farm").replaceChildren(new Option(translate("Select a farm"),""),...list.map(option));
  const previousFarmer = el("farmer").value;
  el("farmer").replaceChildren(new Option(translate("Select a farmer"),""),...people.map(option));
  el("farmer").value = previousFarmer;
  el("monitor").replaceChildren(new Option("Unassigned", ""), ...admins.map(option));
  el("farm").value = selected;
  el("farm").onchange();
}
el("farm").onchange = () => {
  const farm = farms.find(f => f.id === Number(el("farm").value));
  el("selected-farm").hidden = !farm;
  el("crop").elements.crop.value = farm?.crop || "";
  el("plan").textContent = "";
  el("monitor").value = farm?.monitor_id || "";
  el("farm-location").textContent = farm?.location || "";
  if (farm?.parcel) {
    const link = document.createElement("a");
    link.href = "https://www.openstreetmap.org/?mlat=" + farm.parcel.latitude + "&mlon=" + farm.parcel.longitude;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = " · View submitted location ↗";
    el("farm-location").append(link);
  }
};
el("create").onsubmit = event => {
  event.preventDefault();
  const farm = Object.fromEntries(new FormData(event.target));
  review("farms",{farm},"Create farm · " + farm.name);
};
el("assign").onsubmit = event => {
  event.preventDefault();
  review("assign",{assignment:{farm_id:+el("farm").value,user_id:+el("farmer").value}},
    el("farmer").selectedOptions[0].text + " → " + el("farm").selectedOptions[0].text);
};
el("crop").onsubmit = event => {
  event.preventDefault();
  const crop = event.target.elements.crop.value.trim() || null;
  review("crop",{farm_id:+el("farm").value,change:{crop}},el("farm").selectedOptions[0].text + " · " + (crop || "Clear crop"));
};
el("estimate").onclick = () => run(async () => {
  const id = el("farm").value;
  el("plan").textContent = "";
  el("monitor").value = farm?.monitor_id || "";
  el("farm-location").textContent = farm?.location || "";
  if (farm?.parcel) {
    const link = document.createElement("a");
    link.href = "https://www.openstreetmap.org/?mlat=" + farm.parcel.latitude + "&mlon=" + farm.parcel.longitude;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = " · View submitted location ↗";
    el("farm-location").append(link);
  }
  const data = await api("farms/" + id + "/recommendations");
  if (el("farm").value === id) el("plan").textContent = [data.source, data.model_version,
    new Date(data.expires_at).toLocaleString(), ...data.zones.map(z => z.zone + " " + z.hours + " h")].join(" · ");
});
async function events(kind, before) {
  const audit = kind === "audit";
  const items = await api((audit ? "audit" : "developer/inquiries") + (before ? "?before=" + before : ""));
  const list = el(kind);
  if (!before) list.replaceChildren();
  for (const item of items) {
    const row = document.createElement("li");
    row.textContent = (audit
      ? [new Date(item.at).toLocaleString(), "User #" + (item.actor || "—"), item.action, item.target, item.reference, item.details]
      : [item.full_name,item.email,item.contact_phone,item.plan,item.area ? item.area + " " + item.area_unit : item.acres_hundredths / 100 + " acres", item.message]
    ).filter(Boolean).join(" · ");
    list.append(row);
  }
  if (!list.childElementCount) list.textContent = "No records yet.";
  const next = el("older-" + kind);
  next.hidden = items.length < (audit ? 50 : 25);
  next.onclick = () => run(() => events(kind,items.at(-1).id));
}
for (const kind of ["audit","inquiries"]) el("load-" + kind).onclick = () => run(() => events(kind));
el("logout").onclick = () => run(async () => {
  await api("auth/logout",{});
  channel?.postMessage("changed");
  leave();
});
el("check").onclick = () => run(() => refresh(true));
run(async () => { await refresh(true); await events("audit"); });
setInterval(() => {
  if (!document.hidden && !leaving) refresh().catch(() => { if (!leaving) el("checked").textContent = "Connection lost. Refresh to retry."; });
}, 60000);

let updatingLists = false;
async function refreshDirectories() {
  if (document.hidden || leaving || updatingLists) return;
  updatingLists = true;
  try {
    await searchStaff();
    if (!el("leads").hidden) await events("inquiries");
    if (!el("farm-tools").hidden && !el("farm-tools").contains(document.activeElement)) await loadFarms();
  } catch (error) {
    if (!leaving) el("status").textContent = error.message;
  } finally {
    updatingLists = false;
  }
}
setInterval(refreshDirectories, 15000);
window.addEventListener("focus", refreshDirectories);

let staffRows = [];
function renderStaff() {
  const picker = el("staff-picker"), selected = picker.value;
  const term = el("staff-filter").value.trim().toLowerCase();
  const options = staffRows.filter(u => [u.full_name,u.email,u.phone].join(" ").toLowerCase().includes(term));
  picker.replaceChildren(new Option(options.length ? "Select a registered user" : "No matching users", ""),
    ...options.map(u => new Option(u.full_name + " · " + (u.email || u.phone || u.id) + " · " + u.role, u.id)));
  picker.value = options.some(u => String(u.id) === selected) ? selected : "";
  picker.onchange();
}
async function searchStaff() {
  staffRows = await api("developer/staff-search");
  renderStaff();
}
el("staff-filter").oninput = renderStaff;
el("staff-picker").onchange = () => {
  const u = staffRows.find(u => String(u.id) === el("staff-picker").value);
  el("staff-action").disabled = !u || u.role === "developer";
  el("staff-action").textContent = u?.role === "developer" ? "Developer already has admin access" : u?.role === "admin" ? "Remove admin access" : "Grant admin access";
};
el("staff-action").onclick = () => {
  const user = staffRows.find(u => String(u.id) === el("staff-picker").value);
  if (user) review("admin-access",{user_id:user.id,enabled:user.role !== "admin"},
    el("staff-action").textContent + " · " + user.full_name + " · " + (user.email || user.id));
};
el("monitor-form").onsubmit = event => {
  event.preventDefault();
  review("monitor",{farm_id:Number(el("farm").value), admin_id:Number(el("monitor").value) || null},
    el("farm").selectedOptions[0].text + " → " + el("monitor").selectedOptions[0].text);
};
