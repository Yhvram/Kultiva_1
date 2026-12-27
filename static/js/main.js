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
