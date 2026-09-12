"use strict";

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll('input[type="password"]').forEach((field) => {
    if (field.dataset.passwordVisibilityReady === "true") {
      return;
    }

    field.dataset.passwordVisibilityReady = "true";
    const existingGroup = field.closest(".input-group");
    const wrapper = existingGroup || document.createElement("span");
    wrapper.classList.add("input-group", "password-field");
    if (!existingGroup) {
      field.parentNode.insertBefore(wrapper, field);
      wrapper.appendChild(field);
    }

    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "btn btn-outline-secondary password-visibility-toggle";
    toggle.setAttribute("aria-controls", field.id);
    toggle.setAttribute("aria-label", "Mostrar senha");
    toggle.setAttribute("aria-pressed", "false");
    toggle.setAttribute("title", "Mostrar senha");
    toggle.innerHTML = `
      <svg class="password-visibility-icon" viewBox="0 0 24 24" aria-hidden="true">
        <path d="M2.5 12s3.4-6 9.5-6 9.5 6 9.5 6-3.4 6-9.5 6-9.5-6-9.5-6Z"></path>
        <circle cx="12" cy="12" r="2.75"></circle>
        <path class="password-visibility-icon__slash" d="m4 4 16 16"></path>
      </svg>
    `;

    toggle.addEventListener("click", () => {
      const reveal = field.type === "password";
      field.type = reveal ? "text" : "password";
      toggle.setAttribute("aria-pressed", String(reveal));
      toggle.setAttribute("aria-label", reveal ? "Ocultar senha" : "Mostrar senha");
      toggle.setAttribute("title", reveal ? "Ocultar senha" : "Mostrar senha");
      toggle.classList.toggle("is-revealed", reveal);
    });

    wrapper.appendChild(toggle);
  });

});
