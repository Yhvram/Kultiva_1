// Preserve links shared before About Us moved to its own page.
const aboutLink = document.querySelector("a#about");
if (location.hash === "#about" && aboutLink) location.replace(aboutLink.href);

const menuButton = document.querySelector(".menu-toggle");
const nav = document.querySelector(".main-nav");

if (menuButton && nav) {
  menuButton.addEventListener("click", () => {
    const expanded = menuButton.getAttribute("aria-expanded") === "true";
    menuButton.setAttribute("aria-expanded", String(!expanded));
    nav.classList.toggle("nav-open", !expanded);
  });
}

const year = document.querySelector("#year");
if (year) year.textContent = new Date().getFullYear();

nav?.addEventListener("click", () => {
  nav.classList.remove("nav-open");
  menuButton.setAttribute("aria-expanded", "false");
});

document.addEventListener("keydown", event => {
  if (event.key === "Escape" && nav?.classList.contains("nav-open")) {
    nav.classList.remove("nav-open");
    menuButton.setAttribute("aria-expanded", "false");
    menuButton.focus();
  }
});

async function refreshAccountLink() {
  const signup = nav?.querySelector('a[href$="signup.html"]');
  const account = nav?.querySelector('a[href$="workspace.html"]');
  if (!signup || !account) return;
  try {
    const response = await fetch("/api/v1/auth/me", {cache: "no-store"});
    const user = response.ok ? await response.json() : null;
    window.dispatchEvent(new CustomEvent("cultinex-account", {detail:user}));
    const name = user?.username || user?.full_name;
    signup.hidden = Boolean(name);
    const heroAction = document.querySelector(".hero .button-primary");
    if (heroAction) {
      heroAction.href = name ? "app/workspace.html" : "app/signup.html";
      heroAction.textContent = translate(name ? "Open my workspace" : "Create an account");
    }
    if (name) account.textContent = name;
    else if (account.hasAttribute("data-authenticated")) location.reload();
    account.toggleAttribute("data-authenticated", Boolean(name));
    if (user?.role === "farmer" && document.querySelector(".preview")) {
      const response = await fetch("/api/v1/farms", {cache:"no-store"});
      if (!response.ok) return;
      const farms = await response.json();
      if (!farms.length) return;
      const label = translate("My farms");
      const preview = document.querySelector(".preview");
      const demo = document.querySelector(".button-quiet[href$='farmer.html']");
      if (demo) { demo.href = "/app/workspace.html#directory"; demo.textContent = label; }
      preview.href = "/app/workspace.html#directory";
      preview.querySelector("small").textContent = label;
      preview.querySelector("strong").textContent = farms.map(farm => farm.name).join(", ");
      preview.querySelector(".sample > span").textContent = farms[0].location || "";
      preview.querySelector("b").textContent = label + " →";
    }
  } catch {
    // Guest navigation remains available when the session service is offline.
  }
}
window.addEventListener("pageshow", refreshAccountLink);
