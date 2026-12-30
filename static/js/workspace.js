import {setupParcelForm, appendParcelMap} from "./parcels.js";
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
  el("status").textContent = translate(text);
  el("status").classList.toggle("error", error);
}

function signedOut() {
  document.querySelectorAll("form").forEach(form => form.reset());
  for (const id of ["secret", "codes", "person", "farms", "choices", "growers", "picker"]) el(id).replaceChildren();
  window.dispatchEvent(new Event("reset-provider"));
  viewer = null;
  for (const id of ["profile-panel","subscription","operations","history"]) el(id).open = false;
  for (const id of ["staff-tools","farmer-list","assignments","activity"]) el(id).replaceChildren();
  el("account").open = el("mfa").open = false;
  el("query").value = "";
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
    headers, body: JSON.stringify(body), signal: AbortSignal.timeout?.(path === "auth/login" ? 90000 : 15000)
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
    throw new Error(typeof data?.detail === "string" ? data.detail : "Check your details and try again.");
  }
  return data;
}

let viewer;
let busy = false;
async function run(task) {
  if (busy) return;
  busy = true;
  el("status").setAttribute("aria-busy", "true");
  message("Working…");
  const buttons = document.querySelectorAll("main button:enabled:not(#providers button), #logout:enabled");
  buttons.forEach(button => button.disabled = true);
  try {
    await task();
    if (el("status").textContent === translate("Working…")) message("");
  } catch (error) {
    message(error instanceof TypeError || error.name === "TimeoutError" ? "Connection failed. Please retry." : error.message, true);
    el("status").scrollIntoView({block: "nearest"});
    if (el("signin").hidden && el("logout").hidden && el("backup").hidden) signedOut();
  } finally {
    buttons.forEach(button => button.disabled = false);
    el("status").removeAttribute("aria-busy");
    busy = false;
  }
}

function addEstimate(row, farmId) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "nav-login";
  button.textContent = translate("Irrigation estimate");
  const output = document.createElement("div");
  output.className = "estimate";
  output.setAttribute("aria-live", "polite");
  let expiry;
  async function checkEstimate() {
    clearTimeout(expiry);
    output.textContent = translate("Checking Cultinex Brain…");
    try {
      const plan = await api((el("manage").hidden ? "farms/" : "admin/farms/") + farmId + "/recommendations");
      const remaining = Date.parse(plan.expires_at) - Date.now();
      if (!(remaining > 0)) throw new Error("Expired estimate");
      const heading = document.createElement("strong");
      heading.textContent = translate(plan.source === "simulated" ? "Simulation only" : "Model estimate");
      const details = document.createElement("small");
      details.textContent = plan.model_version + " · Observed " +
        new Date(plan.observed_at).toLocaleString() + " · Expires " +
        new Date(plan.expires_at).toLocaleString();
      output.replaceChildren(heading, details);
      for (const zone of plan.zones) {
        const item = document.createElement("div");
        item.className = "zone";
        const name = document.createElement("span");
        name.textContent = zone.zone;
        const duration = document.createElement("b");
        duration.textContent = zone.hours + " h";
        item.append(name, duration);
        output.append(item);
      }
      output.append(translate("Advisory only. No equipment commands sent."));
      expiry = setTimeout(() => { output.textContent = translate("Estimate expired. Check again."); }, remaining);
    } catch (error) {
      output.textContent = translate("Irrigation estimate unavailable.");
      if (el("dashboard").hidden) throw error;
    }
  }
  button.onclick = () => run(checkEstimate);
  row.append(button, output);
  return checkEstimate;
}

async function dashboard() {
  const user = await api("auth/me");
  const adminView = user.role === "developer" && new URLSearchParams(location.search).has("admin");
  const admin = user.role === "admin" || adminView;
  const developer = user.role === "developer" && !adminView;
  if ((admin || developer) && !user.mfa_enabled) return show("enroll");
  viewer = user;
  el("back-profile").hidden = !admin;
  el("back-profile").onclick = () => { document.querySelector(".preferences").click(); el("profile-panel").open = true; };

  el("parcel-panel").hidden = !admin;
  el("parcel-owner").hidden = !admin;
  el("parcel-farmer").disabled = !admin;
  editProfile(false);
  el("profile").elements.full_name.value = user.full_name;
  el("profile").elements.username.value = user.username || "";
  el("subscription").hidden = user.role !== "farmer";
  el("plan").elements.plan.value = user.plan || "";
  el("operations").hidden = el("history").hidden = !admin;
  el("directory").hidden = el("farm-stats").hidden = developer;
  el("staff-tools").replaceChildren();
  el("sections").hidden = developer;
  el("role").textContent = translate(admin ? "PLATFORM ADMINISTRATOR" : "FARMER WORKSPACE");
  el("person").textContent = user.username || user.full_name;
  el("account").hidden = !user.has_password;
  el("manage").hidden = !admin;
  el("farms").replaceChildren();
  el("choices").replaceChildren(new Option(translate("Select a farm"), ""));
  el("heading").textContent = translate("My farms");
  show("dashboard");
  const settingsDialog = document.querySelector("dialog[aria-labelledby=settings-heading]");
  if (settingsDialog) for (const id of ["profile-panel","account"]) settingsDialog.insertBefore(el(id), settingsDialog.lastElementChild);
  if (location.hash === "#profile-panel") { history.replaceState(null, "", location.pathname + location.search); el("back-profile").onclick(); }
  if (developer) {
    el("role").textContent = "DEVELOPER";
    const link = document.createElement("a");
    link.href = "/developer";
    link.className = "button button-primary";
    link.textContent = translate("Open developer console");
    const adminLink = link.cloneNode();
    adminLink.href = "workspace.html?admin";
    adminLink.textContent = "Open admin console";
    el("staff-tools").append(link, adminLink);
    return;
  }
  for (const link of document.querySelectorAll('#sections a[href="#manage"]')) link.hidden = !admin;
  el("pages").hidden = el("filters").hidden = el("welcome").hidden = true;
  el("matches").textContent = "";
  el("growers").replaceChildren(new Option(translate("Select a farmer"), ""));
  for (const id of ["count", "places", "updated"]) el(id).textContent = "—";
  const farms = await api(admin ? "admin/farms" : "farms");
  el("count").textContent = farms.length;
  el("places").textContent = new Set(farms.map(f => f.location.trim().toLowerCase()).filter(Boolean)).size || "—";
  el("updated").textContent = new Date().toLocaleTimeString([], {hour:"2-digit", minute:"2-digit"});
  el("filters").hidden = farms.length < 2;
  el("welcome").hidden = admin || farms.length > 0;
  el("query").value = "";
  el("picker").replaceChildren(new Option(translate("All farms"), ""));
  if (!farms.length && admin) el("farms").textContent = translate("Create your first farm below.");
  for (const farm of farms) {
    const row = document.createElement("article");
    row.dataset.id = farm.id;
    row.dataset.name = farm.name;
    row.dataset.location = farm.location;
    const name = document.createElement("strong");
    name.textContent = farm.name;
    const location = document.createElement("small");
    location.textContent = farm.location;
    row.append(name, location);
    if (farm.parcel) appendParcelMap(row, farm.parcel);
    if (admin) {
      const growers = document.createElement("small");
      growers.className = "assigned";
      row.append(growers);
    }
    const checkEstimate = addEstimate(row, farm.id);
    const crop = document.createElement("form");
    crop.className = "crop-form";
    crop.innerHTML = '<label><span></span><input name="crop" maxlength="100"></label><button class="nav-login"></button>';
    crop.querySelector("span").textContent = translate("Crop");
    crop.elements.crop.value = farm.crop || "";
    const save = crop.querySelector("button");
    const edit = document.createElement("button"), cancel = document.createElement("button");
    edit.type = cancel.type = "button";
    edit.textContent = translate("Edit");
    cancel.textContent = translate("Cancel");
    save.textContent = translate("Save crop");
    crop.append(edit, cancel);
    function editCrop(editing) {
      crop.elements.crop.readOnly = !editing;
      edit.hidden = editing;
      save.hidden = cancel.hidden = !editing;
      crop.elements.crop.value = farm.crop || "";
    }
    edit.onclick = () => { editCrop(true); crop.elements.crop.focus(); };
    cancel.onclick = () => editCrop(false);
    editCrop(false);
    submit(crop, async data => {
      if (crop.elements.crop.readOnly) return;
      const saved = await api((admin ? "admin/farms/" : "farms/") + farm.id + "/crop", {crop: data.crop.trim() || null});
      farm.crop = saved.crop;
      editCrop(false);
      message("Crop saved.");
    });
    row.append(crop);
    if (admin) {
      const remove = document.createElement("button");
      remove.type = "button";
      remove.textContent = "Delete farm";
      remove.onclick = () => {
        if (window.confirm("Permanently delete " + farm.name + " and its assignments?"))
          run(async () => { await api("admin/farms/" + farm.id + "/delete", {}); await dashboard(); });
      };
      row.append(remove);
    }
    el("farms").append(row);
    const title = farm.name + " (#" + farm.id + ")";
    el("picker").add(new Option(title, farm.id));
    if (admin) el("choices").add(new Option(title, farm.id));
    else if (farms.length === 1) await checkEstimate();
  }
  filterFarms();
  el("parcel-target").replaceChildren(new Option("New farm", ""), ...farms.map(f => new Option(f.name + " (#" + f.id + ")", f.id)));
  if (admin) await loadFarmers();
}

async function loadFarmers(selected = "") {
  const users = await api("admin/users");
  el("growers").replaceChildren(new Option(translate("Select a farmer"), ""));
  for (const user of users) {
    el("growers").add(new Option(user.full_name + " · " + (user.email || user.phone), user.id));
  }
  const owner = el("parcel-farmer").value;
  el("parcel-farmer").replaceChildren(...Array.from(el("growers").options, option => option.cloneNode(true)));
  el("parcel-farmer").value = owner;
  el("growers").value = selected;
  const links = await api("admin/memberships");
  await loadAccounts(links);
  const names = new Map(users.map(user => [user.id, user.full_name + " (#" + user.id + ")"]));
  const byFarm = new Map();
  for (const link of links) {
    if (!names.has(link.user_id)) continue;
    if (!byFarm.has(link.farm_id)) byFarm.set(link.farm_id, []);
    byFarm.get(link.farm_id).push(names.get(link.user_id));
  }
  for (const row of el("farms").querySelectorAll("article")) {
    const assigned = byFarm.get(Number(row.dataset.id));
    row.querySelector(".assigned").textContent = assigned?.join(", ") || translate("No farmers assigned");
  }
}

function filterFarms(page = 0) {
  const query = el("query").value.trim().toLowerCase();
  const id = el("picker").value;
  const key = el("sort").value;
  const rows = [...el("farms").querySelectorAll("article")];
  rows.sort((a,b) => a.dataset[key].localeCompare(b.dataset[key]));
  const size = 9;
  let matches = 0;
  for (const row of rows) {
    const farm = row.dataset;
    row.hidden = (id && id !== farm.id) || !(farm.name + " " + farm.location).toLowerCase().includes(query);
    if (!row.hidden) row.hidden = Math.floor(matches++ / size) !== page;
    el("farms").append(row);
  }
  const pages = Math.ceil(matches / size);
  el("pages").hidden = pages <= 1;
  el("page").textContent = (page + 1) + " / " + pages;
  el("previous").hidden = page === 0;
  el("following").hidden = page + 1 >= pages;
  el("previous").onclick = () => filterFarms(page - 1);
  el("following").onclick = () => filterFarms(page + 1);
  el("matches").textContent = rows.length && !matches ? translate("No matching farms") : "";
}
el("filters").oninput = () => filterFarms();

function submit(form, action) {
  form.addEventListener("submit", event => {
    event.preventDefault();
    run(() => action(Object.fromEntries(new FormData(form))));
  });
}

submit(el("change"), async data => {
  await api("auth/password/change", data);
  document.querySelector("dialog[open]")?.close();
  signedOut();
  channel?.postMessage("changed");
  message("Password changed. Sign in again.");
  window.scrollTo(0, 0);
});

submit(el("login"), async data => {
  if (!data.contact_phone) delete data.contact_phone;
  if (!data.otp) delete data.otp;
  try {
    await api("auth/login", data);
  } catch (error) {
    if (error.message.includes("MFA code")) {
      el("mfa").open = true;
      el("login").elements.otp.focus();
    }
    throw error;
  }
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
  document.querySelector("dialog[open]")?.close();
  signedOut();
  channel?.postMessage("changed");
  message("Signed out.");
});

for (const form of document.querySelectorAll("[data-route]")) {
  submit(form, async data => {
    const route = form.dataset.route;
    const result = await api("admin/" + route, data);
    form.reset();
    if (route === "users") await loadFarmers(result.id);
    if (route === "memberships") await loadFarmers();
    if (route === "farms") await dashboard();
    el("status").scrollIntoView({block:"nearest"});
    message(route === "users" ? translate("Farmer created. Farmer ID") + " " + result.id :
      route === "farms" ? "Farm created." : "Farmer assigned.");
  });
}

window.addEventListener("pageshow", event => { if (event.persisted) location.reload(); });
if (csrf()) run(dashboard);
else { signedOut(); message(""); }

window.addEventListener("kultiva-settings", () => {
  if (el("dashboard").hidden || viewer?.role === "developer") return;
  const admin = !el("manage").hidden;
  el("role").textContent = translate(admin ? "PLATFORM ADMINISTRATOR" : "FARMER WORKSPACE");
  const rows = el("farms").querySelectorAll("article");
  el("heading").textContent = translate("My farms") + " (" + rows.length + ")";
  for (const row of rows) {
    row.querySelector("button").textContent = translate("Irrigation estimate");
    row.querySelector(".crop-form span").textContent = translate("Crop");
    row.querySelector(".crop-form button").textContent = translate("Save crop");
  }
  if (el("picker").options.length) el("picker").options[0].text = translate("All farms");
  if (el("growers").options.length) el("growers").options[0].text = translate("Select a farmer");
  if (el("choices").options.length) el("choices").options[0].text = translate("Select a farm");
});

function editProfile(editing) {
  const fields = el("profile").elements;
  fields.contact_phone.readOnly = fields.full_name.readOnly = fields.username.readOnly = !editing;
  el("edit-profile").hidden = editing;
  el("save-profile").hidden = el("cancel-profile").hidden = !editing;
  if (!editing && viewer) {
    fields.contact_phone.value = viewer.contact_phone || "";
    fields.full_name.value = viewer.full_name;
    fields.username.value = viewer.username || "";
  }
}
el("edit-profile").onclick = () => { editProfile(true); el("profile").elements.full_name.focus(); };
el("cancel-profile").onclick = () => editProfile(false);
submit(el("profile"), async data => {
  if (el("save-profile").hidden) return;
  const result = await api("profile", {...data, contact_phone:data.contact_phone || null, username:data.username || null});
  el("person").textContent = result.username || result.full_name;
  Object.assign(viewer, result);
  editProfile(false);
  message("Profile saved.");
});
submit(el("plan"), async data => {
  await api("subscriptions/" + viewer.id, {plan:data.plan || null});
  message("Preference saved.");
});

async function loadAccounts(links) {
  const accounts = await api("admin/accounts");
  const select = el("farmer-list");
  const previous = select.value;
  select.replaceChildren(...accounts.map(a => new Option(a.name + " (#" + a.id + ")", a.id)));
  if (accounts.some(a => String(a.id) === previous)) select.value = previous;
  el("farmer-plan").replaceChildren(...Array.from(el("plan").elements.plan.options, item => item.cloneNode(true)));
  const current = () => accounts[select.selectedIndex];
  select.onchange = () => {
    const account = current();
    el("farmer-controls").hidden = !account;
    el("assignments").replaceChildren();
    if (!account) {
      el("assignments").textContent = translate("No farmers assigned");
      return;
    }
    el("farmer-plan").value = account.plan || "";
    el("toggle-active").textContent = translate(account.active ? "Disable account" : "Enable account");
    for (const link of links.filter(item => item.user_id === account.id)) {
      const button = document.createElement("button");
      button.className = "nav-login";
      const label = Array.from(el("choices").options).find(opt => +opt.value === link.farm_id)?.text;
      button.textContent = translate("Remove assignment") + " · " + label;
      button.onclick = () => run(async () => {
        if (!window.confirm(button.textContent + "?")) return;
        await api("admin/memberships/" + link.farm_id + "/" + account.id + "/remove", {});
        await loadFarmers();
      });
      el("assignments").append(button);
    }
  };
  select.onchange();
  el("toggle-active").onclick = () => run(async () => {
    const account = current();
    if (!window.confirm(el("toggle-active").textContent + " · " + account.name + "?")) return;
    await api("admin/accounts/" + account.id, {active:!account.active});
    await loadFarmers();
  });
}
submit(el("farmer-controls"), async () => {
  await api("subscriptions/" + el("farmer-list").value, {plan:el("farmer-plan").value || null});
  await loadFarmers();
  message("Preference saved.");
});
el("refresh-audit").onclick = () => run(async () => {
  const events = await api("audit");
  el("activity").replaceChildren(...events.map(item => {
    const row = document.createElement("li");
    row.textContent = [new Date(item.at).toLocaleString(), item.action, item.target, item.reference].join(" · ");
    return row;
  }));
});

setupParcelForm(api, run, dashboard);

let updatingLists = false;
async function refreshAdminLists() {
  if (document.hidden || updatingLists || el("dashboard").hidden || el("manage").hidden) return;
  updatingLists = true;
  try {
    if (!el("manage").contains(document.activeElement) && !el("operations").contains(document.activeElement)
        && !el("parcel-form").contains(document.activeElement)) await loadFarmers(el("growers").value);
  } catch (error) {
    message(error.message, true);
  } finally {
    updatingLists = false;
  }
}
setInterval(refreshAdminLists, 15000);
window.addEventListener("focus", refreshAdminLists);
