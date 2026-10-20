"use strict";

(() => {
  // Sem JavaScript o campo "Outros" permanece visível e o servidor o ignora
  // enquanto a opção não estiver marcada.
  document.querySelectorAll("[data-supplier-categories]").forEach((section) => {
    const toggle = section.querySelector("[data-supplier-other-toggle]");
    const wrapper = section.querySelector("[data-supplier-other-field]");
    const input = section.querySelector("[data-supplier-other]");
    if (!(toggle instanceof HTMLInputElement) || !wrapper || !(input instanceof HTMLInputElement)) return;

    const sync = ({ focus = false } = {}) => {
      wrapper.hidden = !toggle.checked;
      input.required = toggle.checked;
      if (toggle.checked && focus) input.focus();
    };
    toggle.addEventListener("change", (event) => sync({ focus: event.isTrusted }));
    sync();
  });
})();
