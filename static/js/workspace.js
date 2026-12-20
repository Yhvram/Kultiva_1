const el = id => document.getElementById(id);
const csrf = () => document.cookie.split("; ").find(c => c.startsWith("tt_csrf="))?.slice(8);
const base = "/api/v1/";
const channel = "BroadcastChannel" in window ? new BroadcastChannel("terratwin-auth") : null;
if (channel) channel.onmessage = () => location.reload();

function show(id) {
  for (const view of ["signin", "enroll", "backup", "dashboard"]) {
    el(view).hidden = view !== id;
  }
  el("logout").hidden = !["enroll", "dashboard"].includes(id);
}

function message(text, error = false) {
  el("status").textContent = text;
  el("status").classList.toggle("error", error);
}

function signedOut() {
  document.querySelectorAll("form").forEach(form => form.reset());
  for (const id of ["secret", "codes", "person", "leads", "farms", "choices"]) el(id).replaceChildren();
  el("setup").hidden = false;
  el("verify").hidden = el("secret").hidden = true;
  show("signin");
}

async function send(path, body) {
  const headers = {};
  if (body) {
    headers["Content-Type"] = "application/json";
    if (csrf()) headers["X-CSRF-Token"] = csrf();
  }
  return fetch(base + path, {
    method: body ? "POST" : "GET", credentials: "include", cache: "no-store",
    headers, body: JSON.stringify(body), signal: AbortSignal.timeout(15000)
  });
}

async function api(path, body) {
  let response = await send(path, body);
  if (response.status === 401 && path !== "auth/login") {
    if (csrf()) {
      const refresh = () => send("auth/refresh", {});
      const rotated = navigator.locks
        ? await navigator.locks.request("terratwin-refresh", refresh) : await refresh();
      if (rotated.ok) response = await send(path, body);
    }
    if (response.status === 401) {
      signedOut();
      throw new Error("Please sign in to continue.");
    }
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) {
    throw new Error(typeof data?.detail === "string" ? data.detail : "Request failed. Check your entries and API connection.");
  }
  return data;
}

let busy = false;
async function run(task) {
  if (busy) return;
  busy = true;
  message("");
  const buttons = document.querySelectorAll("button");
  buttons.forEach(button => button.disabled = true);
  try {
    await task();
  } catch (error) {
    message(error.message, true);
    if (el("signin").hidden && el("logout").hidden && el("backup").hidden) signedOut();
  } finally {
    buttons.forEach(button => button.disabled = false);
    busy = false;
  }
}

function addEstimate(row, farmId) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "nav-login";
  button.textContent = "Irrigation estimate";
  const output = document.createElement("div");
  output.className = "estimate";
  output.setAttribute("aria-live", "polite");
  let expiry;
  button.onclick = () => run(async () => {
    clearTimeout(expiry);
    output.textContent = "Checking Kultiva Brain…";
    try {
      const plan = await api("farms/" + farmId + "/recommendations");
      const remaining = Date.parse(plan.expires_at) - Date.now();
      if (!(remaining > 0)) throw new Error("Expired estimate");
      const heading = document.createElement("strong");
      heading.textContent = plan.source === "simulated" ? "Simulation only" : "Model estimate";
      const details = document.createElement("small");
      details.textContent = plan.model_version + " · Observed " +
        new Date(plan.observed_at).toLocaleString() + " · Expires " +
        new Date(plan.expires_at).toLocaleString();
      output.replaceChildren(heading, details);
      for (const zone of plan.zones) {
        const item = document.createElement("div");
        item.textContent = zone.zone + " · " + zone.hours + " h";
        output.append(item);
      }
      output.append("Advisory only. No equipment commands sent.");
      expiry = setTimeout(() => { output.textContent = "Estimate expired. Check again."; }, remaining);
    } catch (error) {
      output.textContent = "Irrigation estimate unavailable.";
      throw error;
    }
  });
  row.append(button, output);
}

async function dashboard() {
  const user = await api("auth/me");
  const admin = user.role === "admin";
  if (admin && !user.mfa_enabled) return show("enroll");
  el("role").textContent = admin ? "PLATFORM ADMINISTRATOR" : "FARMER WORKSPACE";
  el("person").textContent = user.full_name;
  el("manage").hidden = !admin;
  el("inbox").hidden = !admin;
  el("leads").replaceChildren();
  el("older").hidden = true;
  el("farms").replaceChildren();
  el("choices").replaceChildren(new Option("Select a farm", ""));
  el("heading").textContent = admin ? "All farms" : "My farms";
  show("dashboard");
  const farms = await api(admin ? "admin/farms" : "farms");
  el("heading").textContent += " (" + farms.length + ")";
  if (!farms.length) el("farms").textContent = admin ? "Create your first farm below." : "No farms assigned yet.";
  for (const farm of farms) {
    const row = document.createElement("article");
    row.textContent = [farm.name, farm.location].filter(Boolean).join(" · ");
    addEstimate(row, farm.id);
    el("farms").append(row);
    if (admin) el("choices").add(new Option(farm.name + " (#" + farm.id + ")", farm.id));
  }
}

function submit(form, action) {
  form.addEventListener("submit", event => {
    event.preventDefault();
    run(() => action(Object.fromEntries(new FormData(form))));
  });
}

submit(el("login"), async data => {
  if (!data.otp) delete data.otp;
  await api("auth/login", data);
  el("login").reset();
  channel?.postMessage("changed");
  await dashboard();
});

el("setup").onclick = () => run(async () => {
  const result = await api("auth/mfa/setup", {});
  el("secret").textContent = result.secret;
  el("setup").hidden = true;
  el("verify").hidden = el("secret").hidden = false;
});

submit(el("verify"), async data => {
  const result = await api("auth/mfa/enable", data);
  signedOut();
  el("codes").textContent = result.recovery_codes.join("\n");
  show("backup");
  channel?.postMessage("changed");
});

el("saved").onclick = signedOut;
el("reload").onclick = () => run(dashboard);
el("logout").onclick = () => run(async () => {
  await api("auth/logout", {});
  signedOut();
  channel?.postMessage("changed");
  message("Signed out.");
});

for (const form of document.querySelectorAll("[data-route]")) {
  submit(form, async data => {
    const route = form.dataset.route;
    const result = await api("admin/" + route, data);
    form.reset();
    if (route === "farms") await dashboard();
    message(route === "users" ? "Farmer created. Farmer ID " + result.id :
      route === "farms" ? "Farm created." : "Farmer assigned.");
  });
}

window.addEventListener("pageshow", event => { if (event.persisted) location.reload(); });
if (csrf()) run(dashboard);
else { signedOut(); message(""); }

async function inquiries(before) {
  const rows = await api("admin/inquiries" + (before ? "?before=" + before : ""));
  const list = el("leads");
  list.replaceChildren();
  if (!rows.length) list.textContent = "No inquiries found.";
  for (const item of rows) {
    const entry = document.createElement("article");
    entry.textContent = [
      "#" + item.id + " · " + new Date(item.created_at).toLocaleString(),
      item.full_name + " · " + item.email,
      item.acres_hundredths / 100 + " acres" +
        (item.plan === "automation" ? " · Automation" : " · Digital Twin") +
        " · Estimated ₹" + (item.acres_hundredths * item.rate_paise / 10000).toFixed(2) + "/month",
      item.message
    ].join("\n");
    list.append(entry);
  }
  el("older").hidden = rows.length !== 25;
  el("older").onclick = () => run(() => inquiries(rows.at(-1).id));
}
el("latest").onclick = () => run(() => inquiries());
