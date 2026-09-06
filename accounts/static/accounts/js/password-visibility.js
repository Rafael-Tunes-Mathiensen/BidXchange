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

  const primaryPassword = document.querySelector('input[name="password1"]');
  const confirmationPassword = document.querySelector('input[name="password2"]');
  const guidance = document.querySelector("[data-password-guidance]");
  const matchWarning = document.querySelector("[data-password-match]");

  if (!primaryPassword || !confirmationPassword || !guidance || !matchWarning) {
    return;
  }

  guidance.id ||= "password-guidance";
  matchWarning.id ||= "password-match";
  const describeWith = (field, id) => {
    const ids = new Set(
      (field.getAttribute("aria-describedby") || "").split(/\s+/).filter(Boolean),
    );
    ids.add(id);
    field.setAttribute("aria-describedby", [...ids].join(" "));
  };
  describeWith(primaryPassword, guidance.id);
  describeWith(confirmationPassword, matchWarning.id);

  const normalize = (value) =>
    value
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();

  const personalTokens = () => {
    const fullName = document.querySelector('input[name="full_name"]')?.value || "";
    const email = document.querySelector('input[name="email"]')?.value || "";
    return normalize(`${fullName} ${email.split("@", 1)[0]}`)
      .split(/[^a-z0-9]+/)
      .filter((token) => token.length >= 3);
  };

  const updatePasswordGuidance = () => {
    const password = primaryPassword.value;
    const normalizedPassword = normalize(password);
    const missingRules = {
      length: password.length < 12,
      numeric: /^\d+$/.test(password),
      personal: personalTokens().some((token) => normalizedPassword.includes(token)),
    };

    let missingCount = 0;
    guidance.querySelectorAll("[data-password-rule]").forEach((rule) => {
      const isMissing = missingRules[rule.dataset.passwordRule];
      rule.hidden = !isMissing;
      missingCount += Number(isMissing);
    });

    guidance.hidden = password.length === 0 || missingCount === 0;
    const markInvalid = (field, invalid) => {
      const serverError = document.querySelector(`[data-field-error-for="${CSS.escape(field.id)}"]`);
      const hasError = invalid || Boolean(serverError);
      field.classList.toggle("is-invalid", hasError);
      if (hasError) field.setAttribute("aria-invalid", "true");
      else field.removeAttribute("aria-invalid");
    };
    markInvalid(primaryPassword, password.length > 0 && missingCount > 0);
    const passwordsMatchOrEmpty =
      confirmationPassword.value.length === 0 ||
      confirmationPassword.value === password;
    matchWarning.hidden = passwordsMatchOrEmpty;
    markInvalid(confirmationPassword, !passwordsMatchOrEmpty);
  };

  primaryPassword.addEventListener("input", updatePasswordGuidance);
  confirmationPassword.addEventListener("input", updatePasswordGuidance);
  document.querySelector('input[name="full_name"]')?.addEventListener("input", updatePasswordGuidance);
  document.querySelector('input[name="email"]')?.addEventListener("input", updatePasswordGuidance);
});
