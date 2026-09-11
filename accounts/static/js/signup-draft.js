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
  const limitedFields = Array.from(
    form.querySelectorAll("input[maxlength], textarea[maxlength]"),
  ).filter(
    (field) =>
      field instanceof HTMLInputElement || field instanceof HTMLTextAreaElement,
  );
  const phoneField = form.querySelector("[data-country-phone]");
  let phoneInput = null;

  const formatCnpj = (value) => {
    const digits = value.replace(/\D/g, "").slice(0, 14);

    return digits
      .replace(/^(\d{2})(\d)/, "$1.$2")
      .replace(/^(\d{2})\.(\d{3})(\d)/, "$1.$2.$3")
      .replace(/\.(\d{3})(\d)/, ".$1/$2")
      .replace(/(\d{4})(\d)/, "$1-$2");
  };

  const applyInputMask = (field) => {
    if (field.dataset.inputMask === "cnpj") {
      field.value = formatCnpj(field.value);
    }
  };

  const enforceMaxLength = (field) => {
    if (field.maxLength > 0 && field.value.length > field.maxLength) {
      field.value = field.value.slice(0, field.maxLength);
    }
  };

  const exceedsAvailableLength = (field, insertedText) => {
    const selectionStart = field.selectionStart ?? field.value.length;
    const selectionEnd = field.selectionEnd ?? field.value.length;
    const selectedLength = Math.max(0, selectionEnd - selectionStart);
    const availableLength = field.maxLength - (field.value.length - selectedLength);

    return insertedText.length > Math.max(0, availableLength);
  };

  const showCharacterLimitFeedback = (field) => {
    field.classList.remove("auth-character-limit-rejected");
    void field.offsetWidth;
    field.classList.add("auth-character-limit-rejected");
  };

  try {
    const draft = JSON.parse(sessionStorage.getItem(storageKey));
    fields.forEach((field) => {
      if (!field.value && typeof draft?.[field.name] === "string") {
        field.value = draft[field.name];
      }
      applyInputMask(field);
      enforceMaxLength(field);
    });
  } catch {
    sessionStorage.removeItem(storageKey);
  }

  limitedFields.forEach((field) => {
    field.addEventListener("beforeinput", (event) => {
      if (event.isComposing || !event.inputType.startsWith("insert")) return;

      const insertedText = event.data ?? "";
      if (
        (insertedText && exceedsAvailableLength(field, insertedText)) ||
        (!insertedText && field.value.length >= field.maxLength)
      ) {
        showCharacterLimitFeedback(field);
      }
    });

    field.addEventListener("paste", (event) => {
      const pastedText = event.clipboardData?.getData("text") ?? "";
      if (pastedText && exceedsAvailableLength(field, pastedText)) {
        showCharacterLimitFeedback(field);
      }
    });

    field.addEventListener("input", () => enforceMaxLength(field));
    field.addEventListener("animationend", (event) => {
      if (
        event.animationName === "auth-character-limit-nudge" ||
        event.animationName === "auth-character-limit-flash"
      ) {
        field.classList.remove("auth-character-limit-rejected");
      }
    });
  });

  if (phoneField instanceof HTMLInputElement && window.intlTelInput) {
    const initialPhone = phoneField.value;
    phoneInput = window.intlTelInput(phoneField, {
      countryNameLocale: "pt-BR",
      countryOrder: ["br"],
      countrySearch: true,
      initialCountry: "br",
      placeholderNumberPolicy: "OFF",
      separateDialCode: true,
      showFlags: true,
      strictMode: true,
      uiTranslations: {
        selectedCountryAriaLabel:
          "Alterar país para o número de telefone, selecionado ${countryName} (${dialCode})",
        noCountrySelected: "Selecionar país para o número de telefone",
        countryListAriaLabel: "Lista de países",
        searchPlaceholder: "Buscar país ou código",
        clearSearchAriaLabel: "Limpar busca",
        searchEmptyState: "Nenhum país encontrado",
        searchSummaryAria: (count) =>
          count === 1 ? "1 país encontrado" : `${count} países encontrados`,
      },
    });

    if (initialPhone) phoneInput.setNumber(initialPhone);
  }

  const saveDraft = () => {
    const draft = Object.fromEntries(
      fields.map((field) => [
        field.name,
        field === phoneField && phoneInput
          ? phoneInput.getNumber() || field.value
          : field.value,
      ]),
    );
    try {
      sessionStorage.setItem(storageKey, JSON.stringify(draft));
    } catch {
      // O cadastro continua funcional quando o armazenamento da sessão é bloqueado.
    }
  };

  fields.forEach((field) => {
    field.addEventListener("input", () => {
      applyInputMask(field);
      saveDraft();
    });
  });

  phoneField?.addEventListener("countrychange", saveDraft);
  form.addEventListener("submit", () => {
    if (phoneInput && phoneField?.value.trim()) {
      phoneField.value = phoneInput.getNumber();
    }
  });
})();
