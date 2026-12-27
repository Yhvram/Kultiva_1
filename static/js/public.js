const signup = document.querySelector("#signup");
const quote = document.querySelector("#quote");
const feedback = document.querySelector("#feedback");
const form = signup || quote;
const money = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });
const units = key => Math.round(100 * quote.elements[key].valueAsNumber * Number(document.querySelector("#unit").value));

let rates;
function calculate() {
  const acres = quote.elements.area.validity.valid ? units("area") : 0;
  const plan = quote.elements.plan.value;
  for (const key of ["digital_twin", "automation"]) {
    const rate = rates[key] / 100;
    document.getElementById(key).textContent = money.format(rate) + translate("/acre/month") +
      (acres ? " · " + money.format(rate * acres / 100) + translate("/month") : "");
  }
  const amount = acres * rates[plan] / 10000;
  document.querySelector("#monthly").textContent = amount ? money.format(amount) : "—";
  document.querySelector("#annual").textContent = amount
    ? money.format(amount * 12) + " " + translate("per year") : translate("Enter a valid area");
  document.querySelector("#selected").textContent =
    translate(plan === "automation" ? "Automation (planned)" : "Digital Twin") +
    (amount ? " · " + money.format(amount) + translate("/month") : "");
}

function setUnit(convert) {
  const unit = document.querySelector("#unit");
  const area = quote.elements.area;
  const factor = Number(unit.value);
  const hectares = factor !== 1;
  area.step = hectares ? "0.00001" : "0.01";
  area.min = hectares ? "0.00405" : "0.01";
  area.max = (1000000 / factor).toFixed(hectares ? 5 : 2);
  if (convert && area.value) {
    const acres = area.valueAsNumber * (hectares ? 1 : Number(unit.options[1].value));
    area.value = (acres / factor).toFixed(hectares ? 5 : 2);
  }
}

if (quote) {
  window.addEventListener("kultiva-settings", () => { if (rates) calculate(); });
  const retry = document.querySelector("#retry");
  const unit = document.querySelector("#unit");
  unit.onchange = () => {
    setUnit(true);
    if (rates) calculate();
  };
  setUnit(false);
  function loadRates() {
    retry.hidden = true;
    feedback.textContent = "";
    fetch("/api/v1/pricing", {signal: AbortSignal.timeout(10000)}).then(response => {
      if (!response.ok) throw new Error();
      return response.json();
    }).then(data => {
      rates = data.rates;
      calculate();
      quote.querySelector(".button-primary").disabled = false;
      document.querySelector("#pricing").addEventListener("input", calculate);
    }).catch(() => {
      for (const id of ["digital_twin", "automation"]) document.getElementById(id).textContent = translate("Rates unavailable");
      retry.hidden = false;
      document.querySelector("#annual").textContent = translate("Rates unavailable");
      document.querySelector("#monthly").textContent = "—";
    });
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
      data.acres_hundredths = units("area");
      delete data.area;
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
    const response = await fetch(signup ? "/api/v1/auth/signup" : "/api/v1/inquiries", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify(data), credentials: "omit", signal: AbortSignal.timeout?.(signup ? 90000 : 15000)
    });
    const result = await response.json().catch(() => null);
    if (response.status !== 201 || !result) {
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
    form.reset();
    if (signup) {
      if (result.verification_required) {
        try { sessionStorage.setItem("kultiva.verifyEmail", data.email); } catch {}
        location.replace("access.html?code");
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
      setUnit(false);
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
