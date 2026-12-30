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
    if (name) account.textContent = name;
    else if (account.hasAttribute("data-authenticated")) location.reload();
    account.toggleAttribute("data-authenticated", Boolean(name));
  } catch {
    // Guest navigation remains available when the session service is offline.
  }
}
window.addEventListener("pageshow", refreshAccountLink);
