// Serve the dashboard and API together in production.
const result = document.getElementById("simulation-result");
const local = ["localhost", "127.0.0.1"].includes(location.hostname);
const origin = local && location.port === "5500"
  ? location.protocol + "//" + location.hostname + ":8000"
  : location.origin;

fetch(origin + "/api/v1/brain/simulation", { credentials: "omit" })
  .then(response => {
    if (!response.ok) throw new Error();
    return response.json();
  })
  .then(data => {
    result.textContent = data.source + " · " + data.seasons + " simulated farm-seasons · "
      + data.irrigation_mm.toFixed(1) + " mm mean seasonal irrigation · "
      + (100 * data.relative_yield).toFixed(1) + "% mean relative yield";
  })
  .catch(() => { result.textContent = "Simulation results unavailable."; });
