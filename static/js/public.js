const signup = document.querySelector("#signup");
const quote = document.querySelector("#quote");
const feedback = document.querySelector("#feedback");
const form = signup || quote;
const money = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });
const units = key => Math.round(100 * quote.elements[key].valueAsNumber);

let rates;
function calculate() {
  const acres = quote.elements.area.validity.valid ? units("area") : 0;
  const plan = quote.elements.plan.value;
  for (const key of ["digital_twin", "automation"]) {
    const rate = rates[key] / 100;
    document.getElementById(key).textContent = money.format(rate) + "/acre/month" +
      (acres ? " · " + money.format(rate * acres / 100) + "/month" : "");
  }
  const amount = acres * rates[plan] / 10000;
  document.querySelector("#monthly").textContent = amount ? money.format(amount) : "—";
  document.querySelector("#annual").textContent = amount
    ? money.format(amount * 12) + " per year" : "Enter a valid area";
  document.querySelector("#selected").textContent =
    (plan === "automation" ? "Automation (planned)" : "Digital Twin") +
    (amount ? " · " + money.format(amount) + "/month" : "");
}

if (quote) {
  fetch("/api/v1/pricing").then(response => response.json()).then(data => {
    rates = data.rates;
    calculate();
    quote.querySelector("button").disabled = false;
    document.querySelector("#pricing").addEventListener("input", calculate);
  }).catch(() => {
    for (const id of ["digital_twin", "automation"]) document.getElementById(id).textContent = "Rates unavailable";
    feedback.textContent = "Pricing service unavailable. Please reload to try again.";
  });
}
form.addEventListener("submit", async event => {
  event.preventDefault();
  const button = form.querySelector("button");
  const data = Object.fromEntries(new FormData(form));
  feedback.classList.remove("error");
  button.disabled = true;
  feedback.textContent = "Saving…";
  try {
    if (signup) {
      if (data.password !== data.confirm) throw new Error("Passwords do not match.");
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
      body: JSON.stringify(data), credentials: "omit", signal: AbortSignal.timeout(15000)
    });
    const result = await response.json().catch(() => null);
    if (response.status !== 201 || !result) {
      throw new Error(typeof result?.detail === "string" ? result.detail :
        "Could not save. Check the form and your connection.");
    }
    form.reset();
    if (signup) {
      form.hidden = true;
      feedback.textContent = result.message;
      document.querySelector("#continue").hidden = false;
    } else {
      calculate();
      feedback.textContent = "Inquiry #" + result.id + " saved. Thank you for contacting Kultiva.";
    }
  } catch (error) {
    feedback.classList.add("error");
    feedback.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
