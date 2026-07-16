"use strict";

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll('input[type="password"]').forEach((field) => {
    if (field.dataset.passwordVisibilityReady === "true") {
      return;
    }

    field.dataset.passwordVisibilityReady = "true";
    const wrapper = document.createElement("span");
    wrapper.className = "password-field";
    field.parentNode.insertBefore(wrapper, field);
    wrapper.appendChild(field);

    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "password-visibility-toggle";
    toggle.setAttribute("aria-controls", field.id);
    toggle.setAttribute("aria-label", "Mostrar senha");
    toggle.setAttribute("aria-pressed", "false");
    toggle.textContent = "👁";

    toggle.addEventListener("click", () => {
      const reveal = field.type === "password";
      field.type = reveal ? "text" : "password";
      toggle.setAttribute("aria-pressed", String(reveal));
      toggle.setAttribute("aria-label", reveal ? "Ocultar senha" : "Mostrar senha");
      toggle.classList.toggle("is-revealed", reveal);
    });

    wrapper.appendChild(toggle);
  });
});
