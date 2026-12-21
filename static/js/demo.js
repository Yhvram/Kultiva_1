const zones = document.querySelectorAll(".field-map button");
function updateDemo() {
  const hour = new Date().getHours();
  document.querySelector("#greeting").textContent = translate(hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening");
  const selected = [...zones].findIndex(button => button.getAttribute("aria-pressed") === "true");
  document.querySelector("#reading").textContent = zones[selected].textContent + " · " + translate("Irrigation estimate") + " · " + [2,1,0][selected] + " h";
}
for (const zone of zones) zone.onclick = () => {
  for (const button of zones) button.setAttribute("aria-pressed", String(button === zone));
  updateDemo();
};
window.addEventListener("kultiva-settings", updateDemo);
updateDemo();
