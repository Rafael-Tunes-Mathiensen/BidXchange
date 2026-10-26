"use strict";

(() => {
  const fieldsToSave = [
    "title", "category", "description", "quantity", "unit", "unit_custom",
    "urgency", "closes_at", "delivery_deadline",
  ];
  const lifetime = 24 * 60 * 60 * 1000;
  const validKey = (key) => /^bidxchange:quote-wizard:v1:[\w-]+:[\w-]+$/.test(key || "");
  const validDraftId = (id) => /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id || "");
  const newDraftId = () => {
    if (window.crypto.randomUUID) return window.crypto.randomUUID();
    const bytes = window.crypto.getRandomValues(new Uint8Array(16));
    bytes[6] = (bytes[6] & 15) | 64;
    bytes[8] = (bytes[8] & 63) | 128;
    const hex = [...bytes].map((value) => value.toString(16).padStart(2, "0")).join("");
    return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
  };

  const initialize = () => {
    const completionMarkers = document.querySelectorAll("[data-quote-wizard-completed]");
    completionMarkers.forEach((marker) => {
      if (!validKey(marker.dataset.storageKey)) return;
      try {
        const saved = JSON.parse(window.sessionStorage.getItem(marker.dataset.storageKey));
        if (validDraftId(marker.dataset.draftId) && saved?.draftId === marker.dataset.draftId) {
          window.sessionStorage.removeItem(marker.dataset.storageKey);
        }
      } catch { /* Invalid or unavailable storage must not prevent opening the quote. */ }
    });
    if (completionMarkers.length) {
      const url = new URL(window.location.href);
      if (url.searchParams.has("wizard_completed")) {
        url.searchParams.delete("wizard_completed");
        window.history.replaceState(window.history.state, "", `${url.pathname}${url.search}${url.hash}`);
      }
    }

    const form = document.querySelector("form[data-quote-wizard]");
    if (!form || form.dataset.wizardReady === "true") return;
    const steps = [...form.querySelectorAll("[data-wizard-step]")];
    const controls = form.querySelector("[data-wizard-controls]");
    const progress = form.querySelector("[data-wizard-progress]");
    const actions = form.querySelector("[data-wizard-actions]");
    const back = form.querySelector("[data-wizard-back]");
    const next = form.querySelector("[data-wizard-next]");
    const discard = form.querySelector("[data-wizard-discard]");
    const draftField = form.elements.namedItem("wizard_draft_id");
    if (steps.length !== 3 || !controls || !progress || !actions || !back || !next || !draftField) return;
    if (!validDraftId(draftField.value)) draftField.value = newDraftId();

    const fields = Object.fromEntries(fieldsToSave.map((name) => [name, form.elements.namedItem(name)]));
    if (Object.values(fields).some((field) => !field)) return;
    const status = form.querySelector("[data-wizard-status]");
    const saveStatus = form.querySelector("[data-wizard-save-status]");
    const key = form.dataset.storageKey;
    const serverErrors = new Map();
    let current = 0;
    let shouldPersist = false;
    let storageAvailable = validKey(key);
    const isHistoryNavigation = () => window.performance.getEntriesByType?.("navigation")[0]?.type === "back_forward";

    const describe = (field, id, add) => {
      const ids = new Set((field.getAttribute("aria-describedby") || "").split(/\s+/).filter(Boolean));
      if (add) ids.add(id);
      else ids.delete(id);
      if (ids.size) field.setAttribute("aria-describedby", [...ids].join(" "));
      else field.removeAttribute("aria-describedby");
    };

    form.querySelectorAll(".field-error").forEach((error, index) => {
      const field = error.dataset.fieldErrorFor
        ? document.getElementById(error.dataset.fieldErrorFor)
        : error.closest(".field-group")?.querySelector("input, select, textarea");
      if (!field || !form.contains(field)) return;
      if (!error.id) error.id = `quote-server-error-${index}`;
      describe(field, error.id, true);
      field.setAttribute("aria-invalid", "true");
      field.classList.add("is-invalid");
      serverErrors.set(field, [...(serverErrors.get(field) || []), error]);
    });

    const storageMessage = (message) => { if (saveStatus) saveStatus.textContent = message; };
    const storageFailure = () => {
      storageAvailable = false;
      storageMessage("O salvamento nesta aba está indisponível. Mantenha esta página aberta até salvar a cotação.");
    };
    const snapshot = () => Object.fromEntries(fieldsToSave.map((name) => [name, fields[name].value]));
    const save = () => {
      if (!shouldPersist || !storageAvailable) return;
      try {
        window.sessionStorage.setItem(key, JSON.stringify({ version: 2, draftId: draftField.value, updatedAt: Date.now(), step: current, values: snapshot() }));
        storageMessage("Preenchimento salvo nesta aba por até 24 h. Ainda não enviado.");
      } catch { storageFailure(); }
    };
    const readSaved = (raw) => {
      let saved;
      try { saved = JSON.parse(raw); } catch { return null; }
      const age = Date.now() - saved?.updatedAt;
      const legacy = saved?.version === 1;
      const valid = [1, 2].includes(saved?.version) && validDraftId(saved.draftId) && Number.isFinite(saved.updatedAt)
        && age >= 0 && age < lifetime && Number.isInteger(saved.step)
        && saved.step >= 0 && saved.step < (legacy ? 5 : steps.length) && saved.values
        && fieldsToSave.every((name) => typeof saved.values[name] === "string" && saved.values[name].length <= 50000);
      if (!valid) return null;
      // Preserve progress from the former Necessidade / Especificações / Quantidade steps.
      return { ...saved, step: legacy ? [0, 0, 0, 1, 2][saved.step] : saved.step };
    };
    const restore = (saved) => {
      fieldsToSave.forEach((name) => { fields[name].value = saved.values[name]; });
      draftField.value = saved.draftId;
      current = saved.step;
      shouldPersist = true;
    };

    if (!storageAvailable) storageFailure();
    else if (form.dataset.bound !== "true") {
      try {
        const raw = window.sessionStorage.getItem(key);
        if (raw) {
          const saved = readSaved(raw);
          if (saved) {
            restore(saved);
            storageMessage("Seu progresso foi recuperado nesta aba. Revise os dados antes de enviar.");
          } else {
            window.sessionStorage.removeItem(key);
            storageMessage("O progresso anterior expirou ou não pôde ser recuperado. Comece uma nova cotação.");
          }
        }
      } catch { storageFailure(); }
    }

    const clearError = (field, includeServer = false) => {
      const clientError = document.getElementById(`${field.id}-wizard-error`);
      if (clientError) { describe(field, clientError.id, false); clientError.remove(); }
      if (includeServer) {
        (serverErrors.get(field) || []).forEach((error) => { describe(field, error.id, false); error.remove(); });
        serverErrors.delete(field);
      }
      if (!serverErrors.has(field)) {
        field.removeAttribute("aria-invalid");
        field.classList.remove("is-invalid");
      }
    };
    const showError = (field) => {
      if (serverErrors.has(field)) return;
      clearError(field);
      const error = document.createElement("p");
      error.className = "field-error invalid-feedback d-block";
      error.id = `${field.id}-wizard-error`;
      error.textContent = field.validationMessage || "Revise este campo antes de continuar.";
      const group = field.closest(".field-group");
      (group?.querySelector(".field-feedback") || group || field.parentElement).appendChild(error);
      describe(field, error.id, true);
      field.setAttribute("aria-invalid", "true");
      field.classList.add("is-invalid");
    };

    const localDateTime = (date) => {
      const parts = Object.fromEntries(new Intl.DateTimeFormat("en-GB", {
        timeZone: form.dataset.timeZone || undefined, year: "numeric", month: "2-digit",
        day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
      }).formatToParts(date).map((part) => [part.type, part.value]));
      return `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}`;
    };
    const syncConstraints = () => {
      const other = fields.unit.value === "OTHER";
      const customGroup = fields.unit_custom.closest("[data-unit-custom]");
      if (customGroup) customGroup.hidden = !other;
      fields.unit_custom.required = other;
      if (!other) {
        clearError(fields.unit_custom, true);
        fields.unit_custom.setCustomValidity("");
      }
      Object.values(fields).forEach((field) => {
        field.setCustomValidity(field.required && !field.value.trim() ? "Preencha este campo para continuar." : "");
      });
      const now = Date.now();
      fields.closes_at.min = localDateTime(new Date(Math.ceil((now + 3600000) / 60000) * 60000));
      fields.closes_at.max = localDateTime(new Date(now + 30 * 86400000));
      if (fields.closes_at.value) {
        if (fields.closes_at.value < fields.closes_at.min) fields.closes_at.setCustomValidity("O encerramento deve ocorrer pelo menos 1 hora no futuro.");
        else if (fields.closes_at.value > fields.closes_at.max) fields.closes_at.setCustomValidity("O prazo máximo da cotação é de 30 dias.");
      }
      fields.delivery_deadline.min = fields.closes_at.value.slice(0, 10);
      if (fields.delivery_deadline.value && fields.closes_at.value
        && fields.delivery_deadline.value < fields.closes_at.value.slice(0, 10)) {
        fields.delivery_deadline.setCustomValidity("A entrega não pode ocorrer antes do encerramento da cotação.");
      }
    };

    const review = () => {
      form.querySelectorAll("[data-review-field]").forEach((element) => {
        const name = element.dataset.reviewField;
        const field = fields[name];
        if (!field) return;
        let value = field.value.trim();
        if (name === "unit" && value === "OTHER") value = fields.unit_custom.value.trim();
        else if (field.tagName === "SELECT") value = field.selectedOptions[0]?.textContent.trim() || "";
        else if (value && ["closes_at", "delivery_deadline"].includes(name)) {
          const date = new Date(name === "delivery_deadline" ? `${value}T00:00:00` : value);
          if (!Number.isNaN(date.getTime())) {
            value = new Intl.DateTimeFormat("pt-BR", name === "closes_at"
              ? { dateStyle: "short", timeStyle: "short" } : { dateStyle: "long" }).format(date);
          }
        } else if (name === "quantity" && value && Number.isFinite(Number(value))) {
          value = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 3 }).format(Number(value));
        }
        element.textContent = value || "Ainda não informado";
      });
    };

    const show = (index, { focus = true, persist = true } = {}) => {
      const direction = index < current ? "back" : "forward";
      current = index;
      form.dataset.direction = direction;
      steps.forEach((step, position) => {
        step.hidden = position !== current;
        step.classList.remove("is-entering");
      });
      steps[current].classList.add("is-entering");
      progress.querySelectorAll("[data-wizard-goto]").forEach((button) => {
        const position = Number(button.dataset.wizardGoto);
        button.classList.toggle("is-current", position === current);
        button.classList.toggle("is-complete", position < current);
        if (position === current) button.setAttribute("aria-current", "step");
        else button.removeAttribute("aria-current");
      });
      back.disabled = current === 0;
      next.hidden = current === steps.length - 1;
      actions.hidden = current !== steps.length - 1;
      const publishNote = form.querySelector("[data-wizard-publish-note]");
      if (publishNote) publishNote.hidden = actions.hidden;
      if (status) status.textContent = `Etapa ${current + 1} de ${steps.length} · ${steps[current].dataset.stepTitle}`;
      review();
      if (focus) steps[current].querySelector("h2")?.focus({ preventScroll: false });
      if (persist) save();
    };

    const validateThrough = (last) => {
      syncConstraints();
      let firstInvalid;
      for (let index = 0; index <= last; index += 1) {
        steps[index].querySelectorAll("input, select, textarea").forEach((field) => {
          if (field === fields.unit_custom && fields.unit.value !== "OTHER") return;
          if (!field.checkValidity() || serverErrors.has(field)) {
            showError(field);
            firstInvalid ||= { field, index };
          } else clearError(field);
        });
      }
      if (!firstInvalid) return true;
      show(firstInvalid.index, { focus: false });
      firstInvalid.field.focus({ preventScroll: false });
      return false;
    };
    const goTo = (index) => {
      if (!Number.isInteger(index) || index < 0 || index >= steps.length) return;
      if (index > current && !validateThrough(index - 1)) return;
      show(index);
    };

    back.addEventListener("click", () => goTo(current - 1));
    next.addEventListener("click", () => goTo(current + 1));
    form.querySelectorAll("[data-wizard-goto], [data-wizard-edit]").forEach((button) => {
      button.addEventListener("click", () => goTo(Number(button.dataset.wizardGoto ?? button.dataset.wizardEdit)));
    });
    Object.values(fields).forEach((field) => {
      const changed = () => {
        draftField.value = newDraftId();
        shouldPersist = true;
        clearError(field, true);
        syncConstraints();
        review();
        save();
      };
      field.addEventListener("input", changed);
      field.addEventListener("change", changed);
    });
    form.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" || event.isComposing || event.ctrlKey || event.altKey || event.metaKey
        || event.target.tagName !== "INPUT" || current === steps.length - 1) return;
      event.preventDefault();
      goTo(current + 1);
    });
    form.addEventListener("submit", (event) => {
      if (current < steps.length - 1) {
        event.preventDefault();
        goTo(current + 1);
      } else if (!validateThrough(steps.length - 1)) event.preventDefault();
      if (!event.defaultPrevented) {
        shouldPersist = true;
      }
      save();
    }, true);

    const reset = () => {
      form.reset();
      Object.values(fields).forEach((field) => {
        if (field.tagName === "SELECT") field.selectedIndex = 0;
        else field.value = "";
        clearError(field, true);
      });
      draftField.value = newDraftId();
      form.dataset.bound = "false";
      delete form.dataset.submitting;
      form.querySelectorAll(".is-submitting").forEach((button) => {
        button.classList.remove("is-submitting");
        button.removeAttribute("aria-busy");
        button.querySelector("[data-submit-spinner]")?.remove();
      });
      shouldPersist = false;
    };
    const reconcileHistory = () => {
      try {
        const saved = readSaved(window.sessionStorage.getItem(key));
        if (form.dataset.bound !== "true" || !saved || saved.draftId !== draftField.value) {
          reset();
          if (saved) restore(saved);
          show(saved?.step || 0, { focus: false, persist: false });
          storageMessage(saved
            ? "O progresso mais recente desta aba foi recuperado. Revise os dados antes de enviar."
            : "Não há uma cotação em andamento nesta aba. Você pode começar uma nova.");
        } else shouldPersist = true;
      } catch { storageFailure(); }
      syncConstraints();
      review();
    };
    discard?.addEventListener("click", () => {
      if (shouldPersist || form.dataset.bound === "true") {
        if (!window.confirm("Descartar as informações deste assistente e começar novamente?")) return;
      }
      reset();
      if (storageAvailable) {
        try {
          window.sessionStorage.removeItem(key);
          storageMessage("Progresso descartado. Você pode começar uma nova cotação.");
        } catch { storageFailure(); }
      }
      syncConstraints();
      show(0, { persist: false });
    });
    window.addEventListener("pagehide", save);
    window.addEventListener("pageshow", (event) => {
      if ((event.persisted || isHistoryNavigation()) && storageAvailable) {
        reconcileHistory();
        // Browsers can restore native form values after firing pageshow.
        window.setTimeout(reconcileHistory, 0);
        return;
      }
      syncConstraints();
      review();
    });

    syncConstraints();
    const firstServerField = serverErrors.keys().next().value;
    if (firstServerField) current = steps.findIndex((step) => step.contains(firstServerField));
    if (current < 0) current = 0;
    form.noValidate = true;
    form.dataset.wizardReady = "true";
    controls.hidden = false;
    progress.hidden = false;
    if (discard) discard.hidden = false;
    form.querySelectorAll("[data-wizard-review]").forEach((element) => { element.hidden = false; });
    show(current, { focus: false, persist: false });
    if (isHistoryNavigation() && storageAvailable) reconcileHistory();
    else if (form.dataset.bound === "true") { shouldPersist = true; save(); }
    if (form.dataset.bound === "true") firstServerField?.focus({ preventScroll: false });
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", initialize);
  else initialize();
})();
