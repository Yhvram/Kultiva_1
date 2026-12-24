const result = document.getElementById("simulation-result");
let metrics;

function render() {
  result.textContent = metrics
    ? [metrics.source, metrics.seasons + " " + translate("simulated farm-seasons"),
       metrics.irrigation_mm.toFixed(1) + " " + translate("mm mean seasonal irrigation"),
       (100 * metrics.relative_yield).toFixed(1) + "% " + translate("mean relative yield")].join(" · ")
    : translate("Simulation results unavailable.");
}

fetch("/api/v1/brain/simulation", {credentials:"omit", signal:AbortSignal.timeout(10000)})
  .then(response => {
    if (!response.ok) throw new Error();
    return response.json();
  })
  .then(data => { metrics = data; })
  .catch(() => { metrics = null; })
  .finally(() => {
    render();
    window.addEventListener("kultiva-settings", render);
  });
