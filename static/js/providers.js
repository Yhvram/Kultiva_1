const byId = id => document.getElementById(id);
const signup = byId("signup");
const email = signup || byId("login");
const google = byId("google");
const phone = byId("by-phone");
const sms = byId("sms");
const confirm = byId("confirm-code");
const error = byId("provider-error");
const buttons = [...byId("providers").querySelectorAll("button")];
let sdk, auth, captcha, confirmation, available = {}, notice = "";

function choose(usePhone) {
  captcha?.clear();
  captcha = confirmation = null;
  sms.reset();
  confirm.reset();
  error.textContent = "";
  confirm.hidden = true;
  sms.hidden = !usePhone;
  email.hidden = usePhone;
  if (byId("help")) byId("help").hidden = usePhone;
  byId("by-email").setAttribute("aria-pressed", String(!usePhone));
  phone.setAttribute("aria-pressed", String(usePhone));
}
byId("by-email").onclick = () => choose(false);
phone.onclick = () => choose(true);
byId("restart").onclick = () => {
  confirm.reset();
  confirmation = null;
  confirm.hidden = true;
  sms.hidden = false;
  error.textContent = "";
  byId("mobile").focus();
};
window.addEventListener("reset-provider", () => choose(false));

function showNotice() {
  byId("availability").textContent = translate(notice);
}
window.addEventListener("kultiva-settings", showNotice);

async function init() {
  try {
    const response = await fetch("/api/v1/auth/providers", {signal: AbortSignal.timeout?.(90000)});
    if (!response.ok) throw new Error();
    const config = await response.json();
    if (!config["google.com"] && !config.phone) {
      byId("providers").hidden = true;
      return;
    }
    const base = "https://www.gstatic.com/firebasejs/11.10.0/";
    const app = await import(base + "firebase-app.js");
    sdk = await import(base + "firebase-auth.js");
    auth = sdk.initializeAuth(app.initializeApp(config.config), {
      persistence: sdk.inMemoryPersistence,
      popupRedirectResolver: sdk.browserPopupRedirectResolver
    });
    available = config;
    google.disabled = !config["google.com"];
    phone.disabled = !config.phone;
    google.hidden = google.disabled;
    byId("providers").querySelector(".divider").hidden = google.disabled;
    byId("providers").querySelector(".methods").hidden = phone.disabled;
    byId("providers").hidden = false;
  } catch {
    notice = "Google and phone are unavailable. Please use email.";
  }
  showNotice();
}
init();

async function run(action) {
  error.textContent = "";
  buttons.forEach(button => button.disabled = true);
  email.querySelector(".button-primary").disabled = true;
  try {
    await action();
  } catch (err) {
    const messages = {
      "auth/invalid-verification-code": "Incorrect code. Try again.",
      "auth/code-expired": "Code expired. Request another code.",
      "auth/too-many-requests": "Too many attempts. Try again later.",
      "auth/popup-blocked": "Allow pop-ups to continue with Google.",
      "auth/popup-closed-by-user": "Google sign-in cancelled.",
      "auth/invalid-phone-number": "Enter a valid number with country code."
    };
    error.textContent = translate(err.detail || messages[err.code] || "Unable to verify. Please try again.");
  } finally {
    buttons.forEach(button => button.disabled = false);
    google.disabled = !available["google.com"];
    phone.disabled = !available.phone;
    email.querySelector(".button-primary").disabled = false;
  }
}

async function exchange(user, provider) {
  try {
    const response = await fetch("/api/v1/auth/external", {
      method: "POST", headers: {"Content-Type":"application/json"},
      signal: AbortSignal.timeout?.(90000),
      body: JSON.stringify({
        action: signup ? "signup" : "login", provider, token: await user.getIdToken(),
        full_name: signup ? (provider === "phone" ? byId("mobile-name").value.trim() :
          (user.displayName || user.email?.split("@")[0] || "Farmer").slice(0,160)) : ""
      })
    });
    if (!response.ok) {
      const result = await response.json();
      throw {detail: typeof result.detail === "string" ? result.detail : ""};
    }
    if (window.BroadcastChannel) new BroadcastChannel("terratwin-auth").postMessage("changed");
    location.replace("workspace.html");
  } finally {
    await sdk.signOut(auth);
  }
}

google.onclick = () => run(async () => {
  const result = await sdk.signInWithPopup(auth, new sdk.GoogleAuthProvider());
  await exchange(result.user, "google.com");
});

sms.onsubmit = event => {
  event.preventDefault();
  run(async () => {
    const number = byId("mobile").value.replace(/[\s()-]/g, "");
    if (!/^\+[1-9]\d{7,14}$/.test(number)) throw {code:"auth/invalid-phone-number"};
    auth.languageCode = document.documentElement.lang;
    captcha = new sdk.RecaptchaVerifier(auth, "captcha", {size:"invisible"});
    try {
      confirmation = await sdk.signInWithPhoneNumber(auth, number, captcha);
    } finally {
      captcha?.clear();
      captcha = null;
    }
    sms.hidden = true;
    confirm.hidden = false;
    byId("destination").textContent = number;
    byId("digits").focus();
  });
};

confirm.onsubmit = event => {
  event.preventDefault();
  run(async () => {
    const result = await confirmation.confirm(byId("digits").value);
    await exchange(result.user, "phone");
  });
};
