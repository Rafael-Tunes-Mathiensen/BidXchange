"use strict";

(() => {
  const form = document.querySelector("[data-proposal-wizard]");
  if (!form) return;
  const steps = [...form.querySelectorAll("[data-proposal-step]")];
  const progress = form.querySelector("[data-proposal-progress]");
  const next = form.querySelector("[data-proposal-next]");
  const back = form.querySelector("[data-proposal-back]");
  const exit = form.querySelector("[data-proposal-exit]");
  const submit = form.querySelector("[data-proposal-submit]");
  const status = form.querySelector("[data-proposal-status]");
  const amount = form.elements.namedItem("amount");
  if (steps.length !== 3 || !progress || !next || !back || !exit || !submit || !status || !amount) return;
  let current = 0;
  const controls = (step) => [...step.querySelectorAll("input, textarea, select")];
  const fieldStep = (field) => steps.indexOf(field.closest("[data-proposal-step]"));
  const labels = ["Valor e entrega", "Condições comerciais", "Revisão"];
  const formatDigits = (digits) => {
    const cents = digits.replace(/^0+(?=\d)/, "").padStart(3, "0");
    return `R$ ${cents.slice(0, -2).replace(/\B(?=(\d{3})+(?!\d))/g, ".")},${cents.slice(-2)}`;
  };
  const maskAmount = () => {
    const raw = amount.value;
    amount.setCustomValidity("");
    if (!raw.trim()) return;
    if (!/^\s*(?:R\$\s*)?[\d.,\s]+$/.test(raw)) {
      amount.setCustomValidity("Informe um valor positivo em reais, como R$ 1.234,56.");
      return;
    }
    const digits = raw.replace(/\D/g, "");
    if (!digits) {
      amount.setCustomValidity("Informe o valor total da proposta.");
      return;
    }
    const originalCaret = amount.selectionStart ?? raw.length;
    const rightDigits = raw.slice(originalCaret).replace(/\D/g, "").length;
    amount.value = formatDigits(digits);
    let caret = amount.value.length;
    let remaining = rightDigits;
    while (caret > 0 && remaining > 0) {
      caret -= 1;
      if (/\d/.test(amount.value[caret])) remaining -= 1;
    }
    if (amount.value === raw) caret = originalCaret;
    amount.setSelectionRange(caret, caret);
    if (/^0+$/.test(digits)) amount.setCustomValidity("Informe um valor maior que zero.");
    else if (digits.replace(/^0+/, "").length > 14) amount.setCustomValidity("O valor excede o limite de 12 dígitos antes dos centavos.");
  };
  // Os clientes anteriores e o cache do navegador podem fornecer decimal canônico.
  if (amount.getAttribute("aria-invalid") !== "true") {
    if (/^\d+(?:\.\d{1,2})?$/.test(amount.value)) {
      const [integer, fraction = ""] = amount.value.split(".");
      amount.value = formatDigits(integer + fraction.padEnd(2, "0"));
    }
    maskAmount();
  }

  const updateErrors = () => {
    steps.forEach((step, index) => {
      const hasError = Boolean(step.querySelector('[aria-invalid="true"]'));
      const hint = progress.children[index]?.querySelector("[data-proposal-step-error]");
      if (hint) hint.hidden = !hasError;
    });
  };
  const review = () => {
    form.querySelectorAll("[data-proposal-review]").forEach((target) => {
      const name = target.dataset.proposalReview;
      const field = form.elements.namedItem(name);
      let value = field.value.trim() || "Não informado";
      if (name === "issues_tax_document") value = field.checked ? "Sim" : "Não";
      if (name === "delivery_date" && field.value) value = field.value.split("-").reverse().join("/");
      target.textContent = value;
    });
  };
  const show = (index, focus = true) => {
    current = index;
    steps.forEach((step, position) => { step.hidden = position !== index; });
    [...progress.querySelectorAll("button")].forEach((button, position) => {
      if (position === index) button.setAttribute("aria-current", "step");
      else button.removeAttribute("aria-current");
      button.classList.toggle("is-complete", position < index);
    });
    back.hidden = index === 0;
    exit.hidden = index !== 0;
    next.hidden = index === 2;
    submit.hidden = index !== 2;
    next.textContent = index === 1 ? "Revisar proposta →" : "Continuar →";
    status.textContent = `Etapa ${index + 1} de 3 · ${labels[index]}`;
    if (index === 2) review();
    updateErrors();
    if (focus) steps[index].querySelector("h3")?.focus();
  };
  const clearError = (field) => {
    field.removeAttribute("aria-invalid");
    field.classList.remove("is-invalid");
    const container = form.querySelector(`[data-field-errors="${field.name}"]`);
    container?.replaceChildren();
  };
  const validate = (indices) => {
    let first = null;
    indices.forEach((index) => controls(steps[index]).forEach((field) => {
      if (field.checkValidity()) return;
      first ||= field;
      clearError(field);
      const container = form.querySelector(`[data-field-errors="${field.name}"]`);
      if (container) {
        const error = document.createElement("p");
        error.className = "field-error";
        error.textContent = field.validationMessage;
        container.appendChild(error);
        const describedBy = new Set((field.getAttribute("aria-describedby") || "").split(/\s+/).filter(Boolean));
        describedBy.add(container.id);
        field.setAttribute("aria-describedby", [...describedBy].join(" "));
      }
      field.setAttribute("aria-invalid", "true");
      field.classList.add("is-invalid");
    }));
    if (first) {
      show(fieldStep(first), false);
      status.textContent = `Etapa ${current + 1} de 3 · Revise os campos indicados.`;
      first.focus();
    }
    if (!first && !form.querySelector('[aria-invalid="true"]')) {
      const notice = form.querySelector('[data-form-status][data-form-status-source="client-validation"]');
      if (notice) {
        notice.hidden = true;
        notice.textContent = "";
        delete notice.dataset.formStatusSource;
      }
    }
    return !first;
  };
  const go = (index) => {
    if (form.dataset.asyncSubmitting === "true") return;
    if (index > current && !validate(Array.from({ length: index }, (_, position) => position))) return;
    show(index);
  };
  next.addEventListener("click", () => go(Math.min(current + 1, 2)));
  back.addEventListener("click", () => go(Math.max(current - 1, 0)));
  progress.querySelectorAll("[data-proposal-goto]").forEach((button) => {
    button.addEventListener("click", () => go(Number(button.dataset.proposalGoto)));
  });
  form.querySelectorAll("[data-proposal-edit]").forEach((button) => {
    button.addEventListener("click", () => {
      if (form.dataset.asyncSubmitting === "true") return;
      const field = form.elements.namedItem(button.dataset.proposalEdit);
      show(fieldStep(field), false);
      field.focus();
    });
  });
  form.addEventListener("input", (event) => {
    const field = event.target;
    if (!field.name || field.type === "hidden") return;
    if (field === amount) maskAmount();
    clearError(field);
    updateErrors();
  });
  // Antes dos listeners de envio compartilhados, inclusive ao pressionar Enter.
  form.addEventListener("submit", (event) => {
    if (current < 2) {
      event.preventDefault();
      event.stopImmediatePropagation();
      go(current + 1);
    } else if (!validate([0, 1])) {
      event.preventDefault();
      event.stopImmediatePropagation();
    }
  }, true);
  form.addEventListener("form:errors", () => {
    const first = form.querySelector('[aria-invalid="true"]');
    if (first) show(fieldStep(first), false);
    updateErrors();
  });
  form.noValidate = true;
  progress.hidden = false;
  const firstError = form.querySelector('[aria-invalid="true"]');
  show(firstError ? fieldStep(firstError) : 0, false);
})();
