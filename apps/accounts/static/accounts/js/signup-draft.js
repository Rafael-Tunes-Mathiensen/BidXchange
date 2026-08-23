"use strict";

(() => {
  const form = document.querySelector("[data-signup-form]");
  if (!form) return;

  const storageKey = "bidxchange:signup-draft:v1";
  const safeFieldNames = [
    "full_name",
    "email",
    "legal_name",
    "trade_name",
    "cnpj",
    "phone",
    "address",
  ];
  const fields = safeFieldNames
    .map((name) => form.elements.namedItem(name))
    .filter((field) => field instanceof HTMLInputElement);

  try {
    const draft = JSON.parse(sessionStorage.getItem(storageKey));
    fields.forEach((field) => {
      if (!field.value && typeof draft?.[field.name] === "string") {
        field.value = draft[field.name];
      }
    });
  } catch {
    sessionStorage.removeItem(storageKey);
  }

  const saveDraft = () => {
    const draft = Object.fromEntries(fields.map((field) => [field.name, field.value]));
    try {
      sessionStorage.setItem(storageKey, JSON.stringify(draft));
    } catch {
      // O cadastro continua funcional quando o armazenamento da sessão é bloqueado.
    }
  };

  fields.forEach((field) => field.addEventListener("input", saveDraft));
})();
