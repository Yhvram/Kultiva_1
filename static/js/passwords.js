for (const input of document.querySelectorAll('input[type=password]')) {
  const wrapper = document.createElement("div");
  wrapper.className = "password-box";
  const label = input.closest("label");
  label.after(wrapper);
  wrapper.append(label);
  const toggle = document.createElement("button");
  toggle.type = "button";
  toggle.className = "reveal";
  function visibility(show) {
    toggle.setAttribute("aria-pressed", String(show));
    input.type = show ? "text" : "password";
    toggle.textContent = translate(show ? "Hide" : "Show");
  }
  toggle.onclick = () => visibility(input.type === "password");
  input.form.addEventListener("reset", () => visibility(false));
  window.addEventListener("kultiva-settings", () => visibility(input.type === "text"));
  wrapper.append(toggle);
  visibility(false);
}

const password = document.querySelector('#signup [name=password]');
if (password) {
  password.oninput = () => {
    const checks = [password.value.length >= 12, /\p{L}/u.test(password.value), /\p{Nd}/u.test(password.value)];
    document.querySelectorAll("#rule span").forEach((node, i) => node.classList.toggle("pass", checks[i]));
  };
}
