const form = document.querySelector("main form");
const status = document.getElementById("status");
const profile = form.id === "profile";
let user;
async function request(path, body) {
  const token = document.cookie.split("; ").find(c => c.startsWith("tt_csrf="))?.slice(8);
  const response = await fetch("/api/v1/" + path, {
    method:body ? "POST" : "GET", cache:"no-store", credentials:"same-origin",
    headers:body ? {"Content-Type":"application/json","X-CSRF-Token":token || ""} : {},
    body:body && JSON.stringify(body)
  });
  if (response.status === 401) location.replace("/app/workspace.html");
  const result = await response.json();
  if (!response.ok) throw Error(typeof result.detail === "string" ? result.detail : "Request failed.");
  return result;
}
function edit(enabled) {
  for (const name of ["full_name","username","contact_phone"]) {
    form.elements[name].readOnly = !enabled;
    form.elements[name].value = user[name] || "";
  }
  document.getElementById("edit-profile").hidden = enabled;
  for (const id of ["save-profile","cancel-profile"]) document.getElementById(id).hidden = !enabled;
}
form.hidden = true;
try {
  user = await request("auth/me");
  document.body.dataset.accountSettings = user.has_password ? "password" : "profile";
  if (profile) {
    edit(false);
    document.getElementById("edit-profile").onclick = () => edit(true);
    document.getElementById("cancel-profile").onclick = () => edit(false);
  }
  form.hidden = !profile && !user.has_password;
  if (!profile && !user.has_password) {
    status.textContent = user.email ? "You sign in through Google. Manage your password in your Google Account." :
      "You sign in with a phone verification code. This account has no password.";
    if (user.email) {
      const manage = document.createElement("a");
      manage.href = "https://myaccount.google.com/security";
      manage.target = "_blank";
      manage.rel = "noopener noreferrer";
      manage.className = "button nav-login";
      manage.textContent = "Open Google Account security";
      status.after(manage);
    }
  }
} catch (error) { status.textContent = error.message; }
form.onsubmit = async event => {
  event.preventDefault();
  if (profile && form.elements.full_name.readOnly) return;
  const data = Object.fromEntries(new FormData(form));
  try {
    if (profile) {
      const result = await request("profile", {...data, username:data.username || null, contact_phone:data.contact_phone || null});
      Object.assign(user,result);
      edit(false);
      status.textContent = translate("Profile saved.");
    } else {
      await request("auth/password/change",data);
      if ("BroadcastChannel" in window) new BroadcastChannel("terratwin-auth").postMessage("changed");
      location.replace("/app/workspace.html");
    }
  } catch (error) { status.textContent = translate(error.message); }
};
