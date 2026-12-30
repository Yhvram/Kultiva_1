const signup = document.querySelector("#signup");
let accountQuote = false;
const quote = document.querySelector("#quote");
const feedback = document.querySelector("#feedback");
const form = signup || quote;
const money = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });
// Only input events from the area field replace the original decimal text.
// All arithmetic before currency formatting uses integer ratios.
function decimal(text) {
  const [whole, fraction = ""] = text.split(".");
  return { n: BigInt(whole + fraction), d: 10n ** BigInt(fraction.length) };
}
function roundRatio(n, d) {
  return (n + d / 2n) / d;
}

let rates, policy, source, hundredths;
const unit = document.querySelector("#unit");
const area = quote?.elements.area;
function rememberArea() {
  source = { text: area.value, unit: unit.value };
}

function calculate() {
  const rule = policy[source.unit];
  const text = source.text;
  const places = (text.split(".")[1] || "").length;
  let error = "";
  if (!text || text.length > 32 || !/^(?:[0-9]+(?:[.][0-9]*)?|[.][0-9]+)$/.test(text)) {
    error = translate("Enter a positive decimal number.");
  } else if (places > rule.places) {
    error = translate("Use at most {n} decimal places.").replace("{n}", rule.places);
  } else if (Number(text) < Number(rule.min) || Number(text) > Number(rule.max)) {
    error = translate("Enter {min} to {max} {unit}.").replace("{min}", rule.min)
      .replace("{max}", rule.max).replace("{unit}", unit.querySelector(`option[value="${source.unit}"]`).textContent);
  }
  const basis = document.querySelector("#area-basis");
  let numerator = 0n, denominator = 1n;
  hundredths = 0;
  if (error) {
    unit.value = source.unit;
    basis.textContent = "";
  } else {
    const value = decimal(text);
    const factor = decimal(rule.factor);
    const n = value.n * factor.n;
    const d = value.d * factor.d * BigInt(rule.divisor || 1);
    hundredths = Number(roundRatio(n * 100n, d));
    numerator = n;
    denominator = d;
    basis.textContent = text + " " + unit.selectedOptions[0].textContent;

  }
  area.setCustomValidity(error);
  area.setAttribute("aria-invalid", String(Boolean(error)));
  document.querySelector("#area-error").textContent = error;
  const plan = quote.elements.plan.value;
  const price = (key, months = 1) => Number(roundRatio(numerator * BigInt(rates[key] * months), denominator));
  const perUnit = new Intl.NumberFormat("en-IN", {style: "currency", currency: "INR", maximumFractionDigits: 6});
  for (const key of ["digital_twin", "automation"]) {
    document.getElementById(key).textContent = perUnit.format(rates[key] * Number(rule.factor) / (100 * Number(rule.divisor || 1))) + "/" + unit.selectedOptions[0].textContent + translate("/month") +
      (!error ? " · " + money.format(price(key) / 100) + translate("/month") : "");
  }
  const saving = rupees => money.format(Number(roundRatio(numerator * BigInt(rupees * 100), denominator)) / 100);
  document.querySelector("#savings").textContent = error ? "Enter a valid area." :
    "Pesticides " + saving(100) + " · Labour " + saving(200) + " · Total " + saving(300);
  const paise = price(plan);
  document.querySelector("#monthly").textContent = !error ? money.format(paise / 100) : "—";
  document.querySelector("#annual").textContent = !error
    ? money.format(price(plan, 12) / 100) + " " + translate("per year") : translate("Enter a valid area");
  document.querySelector("#selected").textContent =
    translate(plan === "automation" ? "Automation (planned)" : "Digital Twin") +
    (!error ? " · " + money.format(paise / 100) + translate("/month") : "");
}

if (quote) {
  window.addEventListener("cultinex-account", event => {
    accountQuote = Boolean(event.detail);
    for (const name of ["full_name","email"]) {
      quote.elements[name].disabled = accountQuote;
      quote.elements[name].closest("label").hidden = accountQuote;
    }
  });
  const retry = document.querySelector("#retry");
  rememberArea();
  area.oninput = () => {
    rememberArea();
    if (rates) calculate();
  };
  unit.disabled = true;
  unit.onchange = area.oninput;
  for (const radio of document.querySelectorAll('[name="plan"]')) {
    radio.onchange = () => { if (rates) calculate(); };
  }
  function unavailable() {
    for (const id of ["digital_twin", "automation", "annual"]) {
      document.getElementById(id).textContent = translate("Rates unavailable");
    }
    retry.hidden = false;
    document.querySelector("#monthly").textContent = "—";
  }
  window.addEventListener("kultiva-settings", () => {
    if (rates) calculate();
    else if (!retry.hidden) unavailable();
  });
  async function loadRates() {
    retry.hidden = true;
    feedback.textContent = "";
    try {
      const response = await fetch("/api/v1/pricing", {signal: AbortSignal.timeout(10000)});
      if (!response.ok) throw new Error();
      const data = await response.json();
      policy = data.area_policy;
      rates = data.rates;
      calculate();
      unit.disabled = false;
      quote.querySelector(".button-primary").disabled = false;
    } catch {
      rates = null;
      unavailable();
    }
  }
  retry.onclick = loadRates;
  loadRates();
}
form.addEventListener("submit", async event => {
  event.preventDefault();
  const button = form.querySelector(".button-primary");
  const data = Object.fromEntries(new FormData(form));
  feedback.classList.remove("error");
  if (button.disabled) return;
  button.disabled = true;
  feedback.textContent = translate("Saving…");
  try {
    if (signup) {
      data.full_name = data.full_name.trim();
      data.email = data.email.trim();
      if (data.password !== data.confirm) throw new Error(translate("Passwords do not match."));
      delete data.confirm;
    } else {
      data.acres_hundredths = hundredths;
      data.area = source.text;
      data.area_unit = source.unit;
      const crops = new FormData(quote).getAll("crop");
      const other = document.querySelector("#other-crop").value.trim();
      if (other) crops.push(other);
      delete data.crop;
      if (crops.length) {
        data.message = ["Crops · " + crops.join(", "), data.message].filter(Boolean).join("\n");
        if (data.message.length > 1500) {
          throw new Error("Please shorten your farm notes by " + (data.message.length - 1500) + " characters.");
        }
      }
    }
    const response = await fetch(signup ? "/api/v1/auth/signup" : accountQuote ? "/api/v1/account/inquiries" : "/api/v1/inquiries", {
      method: "POST", headers: {"Content-Type": "application/json", ...(accountQuote ? {"X-CSRF-Token": document.cookie.split("; ").find(v => v.startsWith("tt_csrf="))?.slice(8) || ""} : {})},
      body: JSON.stringify(data), credentials: accountQuote ? "same-origin" : "omit", signal: AbortSignal.timeout?.(signup ? 90000 : 15000)
    });
    const result = await response.json().catch(() => null);
    if (response.status !== 201 || !result) {
      if (signup && response.status === 503 && typeof result?.detail === "string") throw new Error(result.detail);
      if (signup && response.status === 422 && Array.isArray(result?.detail)) {
        const field = result.detail[0]?.loc?.[1];
        const hints = {
          full_name: "Enter at least two characters for your name.",
          username: "Use 3–30 letters (A–Z), numbers or underscores.",
          email: "Enter a valid email address.",
          password: "Password must contain between 12 and 128 characters."
        };
        if (Object.hasOwn(hints, field)) {
          form.elements[field].focus();
          throw new Error(hints[field]);
        }
      }
      if (response.status >= 500) throw new Error("Connection failed. Please retry.");
      throw new Error(typeof result?.detail === "string" ? result.detail :
        "Check your details and try again.");
    }
    if (!signup || !result.verification_required) form.reset();
    if (signup) {
      if (result.verification_required) {
        try { sessionStorage.setItem("kultiva.verifyEmail", data.email); } catch {}
        showCode(data.email, data.password);
        return;
      }
      form.hidden = true;
      document.querySelector("#providers").hidden = true;
      document.querySelector("#next").hidden = false;
      feedback.textContent = translate(result.message);
      const next = document.querySelector("#continue");
      next.hidden = false;
      next.focus();
    } else {
      rememberArea();
      calculate();
      feedback.textContent = translate("Inquiry") + " #" + result.id + " " + translate("saved. Thank you for contacting Cultinex.");
    }
  } catch (error) {
    feedback.classList.add("error");
    feedback.textContent = translate(error.name === "Error" ? error.message : "Connection failed. Please retry.");
    feedback.scrollIntoView({block:"nearest"});
  } finally {
    button.disabled = false;
  }
});

const codeForm = document.getElementById("email-code");
function showCode(email, password = "") {
  signup.hidden = true;
  document.getElementById("providers").hidden = true;
  codeForm.hidden = false;
  codeForm.elements.email.value = email;
  codeForm.elements.password.value = password;
  feedback.textContent = "";
  codeForm.elements.code.focus();
}

if (codeForm) {
  let pending = "";
  try { pending = sessionStorage.getItem("kultiva.verifyEmail") || ""; } catch {}
  if (pending) showCode(pending);
  const resend = document.getElementById("resend-code");
  const change = document.getElementById("change-email");
  change.onclick = () => {
    try { sessionStorage.removeItem("kultiva.verifyEmail"); } catch {}
    codeForm.reset();
    codeForm.hidden = true;
    signup.hidden = false;
    signup.elements.email.focus();
    feedback.textContent = "Correct your details and request a new code.";
  };
  async function handleCode(sendAgain) {
    if (!codeForm.elements.password.reportValidity()) return;
    const data = Object.fromEntries(new FormData(codeForm));
    if (sendAgain) {
      delete data.code;
      feedback.classList.remove("error");
      feedback.textContent = "Sending verification email…";
    }
    const buttons = codeForm.querySelectorAll("button");
    buttons.forEach(button => button.disabled = true);
    try {
      const response = await fetch("/api/v1/auth/" + (sendAgain ? "resend-code" : "verify-email"), {
        method: "POST", credentials: "omit", headers: {"Content-Type":"application/json"},
        body: JSON.stringify(data), signal: AbortSignal.timeout(90000)
      });
      const result = await response.json();
      if (!response.ok || (!sendAgain && result.verified !== true)) {
        throw new Error(typeof result.detail === "string" ? result.detail : "Verification failed. Try again.");
      }
      feedback.classList.remove("error");
      feedback.textContent = translate(result.message);
      if (sendAgain) {
        codeForm.elements.code.value = "";
        codeForm.elements.code.focus();
      } else {
        try { sessionStorage.removeItem("kultiva.verifyEmail"); } catch {}
        signup.reset();
        codeForm.reset();
        codeForm.hidden = true;
        document.getElementById("continue").hidden = false;
      }
    } catch (error) {
      feedback.classList.add("error");
      feedback.textContent = translate(error.name === "Error" ? error.message : "Connection failed. Please retry.");
    } finally {
      buttons.forEach(button => button.disabled = false);
    }
  }
  codeForm.onsubmit = event => { event.preventDefault(); handleCode(false); };
  resend.onclick = () => handleCode(true);
}
