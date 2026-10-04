"use strict";

(() => {
  const form = document.querySelector("[data-signup-form]");
  if (!form) return;

  const storageKey = "bidxchange:signup-draft:v2";
  const addressNames = ["postal_code", "street", "number", "complement", "district", "city", "state"];
  const safeFieldNames = [
    "full_name",
    "email",
    "legal_name",
    "trade_name",
    "cnpj",
    "phone",
    ...addressNames,
  ];
  const fields = safeFieldNames
    .map((name) => form.elements.namedItem(name))
    .filter((field) => field instanceof HTMLInputElement || field instanceof HTMLSelectElement);
  const limitedFields = Array.from(
    form.querySelectorAll("input[maxlength], textarea[maxlength]"),
  ).filter(
    (field) =>
      field instanceof HTMLInputElement || field instanceof HTMLTextAreaElement,
  );
  const phoneField = form.querySelector("[data-country-phone]");
  const signupAlert = document.querySelector("[data-signup-alert]");
  const submitButton = form.querySelector('button[type="submit"]');
  const validationFieldNames = [
    "full_name",
    "email",
    "legal_name",
    "trade_name",
    "cnpj",
    "phone",
    ...addressNames,
    "password1",
    "password2",
    "terms_accepted",
  ];
  const validationFields = validationFieldNames
    .map((name) => form.elements.namedItem(name))
    .filter((field) =>
      field instanceof HTMLInputElement || field instanceof HTMLTextAreaElement || field instanceof HTMLSelectElement,
    );
  let phoneInput = null;
  let hasAttemptedSubmit = false;
  let isSubmitting = false;
  const steps = Array.from(form.querySelectorAll("[data-signup-step]"));
  const stepButtons = Array.from(form.querySelectorAll("[data-signup-goto]"));
  const backButton = form.querySelector("[data-signup-back]");
  const nextButton = form.querySelector("[data-signup-next]");
  let currentStep = 0;
  const showStep = (index, focus = true) => {
    currentStep = index;
    steps.forEach((step, i) => { step.hidden = i !== index; });
    stepButtons.forEach((button, i) => {
      if (i === index) button.setAttribute("aria-current", "step");
      else button.removeAttribute("aria-current");
    });
    if (backButton) backButton.disabled = index === 0;
    if (nextButton) nextButton.hidden = index === steps.length - 1;
    if (submitButton) submitButton.hidden = index !== steps.length - 1;
    const status = form.querySelector("[data-signup-step-status]");
    if (status) status.textContent = `Etapa ${index + 1} de ${steps.length}`;
    if (focus) {
      const legend = steps[index]?.querySelector("legend");
      legend?.setAttribute("tabindex", "-1");
      legend?.focus();
    }
  };

  const formatCnpj = (value) => {
    const digits = value.replace(/\D/g, "").slice(0, 14);

    return digits
      .replace(/^(\d{2})(\d)/, "$1.$2")
      .replace(/^(\d{2})\.(\d{3})(\d)/, "$1.$2.$3")
      .replace(/\.(\d{3})(\d)/, ".$1/$2")
      .replace(/(\d{4})(\d)/, "$1-$2");
  };

  const cnpjIsValid = (value) => {
    const digits = value.replace(/\D/g, "");
    if (digits.length !== 14 || /^(\d)\1{13}$/.test(digits)) return false;

    const checkDigit = (base, weights) => {
      const remainder = base
        .split("")
        .reduce((total, digit, index) => total + Number(digit) * weights[index], 0) % 11;
      return remainder < 2 ? "0" : String(11 - remainder);
    };

    const first = checkDigit(digits.slice(0, 12), [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]);
    const second = checkDigit(digits.slice(0, 12) + first, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]);
    return digits.slice(-2) === first + second;
  };

  const normalizedWords = (value) =>
    value
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLocaleLowerCase("pt-BR")
      .split(/[^a-z0-9]+/)
      .filter((word) => word.length >= 4);

  const passwordIsSimilarToUserData = (password) => {
    const comparablePassword = password.toLocaleLowerCase("pt-BR");
    const fullName = form.elements.namedItem("full_name")?.value ?? "";
    const email = form.elements.namedItem("email")?.value ?? "";
    const userWords = normalizedWords(fullName).concat(normalizedWords(email));

    return userWords.some((word) => comparablePassword.includes(word));
  };

  const fieldFeedback = (field) =>
    form.querySelector(`[data-field-feedback-container="${field.id}"]`);

  const clearFieldError = (field) => {
    const feedback = fieldFeedback(field);
    feedback?.replaceChildren();
    field.classList.remove("is-invalid");
    field.removeAttribute("aria-invalid");
    const describedBy = (field.getAttribute("aria-describedby") || "").split(/\s+/)
      .filter((id) => id && id !== feedback?.id);
    if (describedBy.length) field.setAttribute("aria-describedby", describedBy.join(" "));
    else field.removeAttribute("aria-describedby");
  };

  const showFieldError = (field, messages) => {
    const feedback = fieldFeedback(field);
    clearFieldError(field);
    if (!messages.length) return;

    field.classList.add("is-invalid");
    field.setAttribute("aria-invalid", "true");
    if (feedback?.id) {
      field.setAttribute("aria-describedby", [field.getAttribute("aria-describedby"), feedback.id]
        .filter(Boolean).join(" "));
    }
    messages.forEach((message) => {
      const error = document.createElement("p");
      error.className = "field-error";
      error.dataset.fieldErrorFor = field.id;
      error.textContent = message;
      feedback?.append(error);
    });
  };

  const showSignupAlert = (message) => {
    if (!signupAlert) return;
    signupAlert.textContent = message;
    signupAlert.hidden = false;
  };

  const clearSignupAlert = () => {
    if (!signupAlert) return;
    signupAlert.hidden = true;
    signupAlert.replaceChildren();
  };

  const passwordRules = (value) => ({
    length: value.length >= 12,
    numeric: !/^\d+$/.test(value),
    personal: !passwordIsSimilarToUserData(value),
  });

  const validateField = (field) => {
    const value = field.name.startsWith("password") ? field.value : field.value.trim();
    const errors = [];

    if (field.name === "terms_accepted") {
      if (!(field instanceof HTMLInputElement) || !field.checked) {
        errors.push("Você precisa aceitar os Termos de Uso e a Política de Privacidade para criar a conta.");
      }
      return errors;
    }

    if (field.required && !value) {
      errors.push("Este campo é obrigatório.");
      return errors;
    }
    if (!value) return errors;

    if (field.maxLength > 0 && value.length > field.maxLength) {
      errors.push(`Informe no máximo ${field.maxLength} caracteres.`);
    }

    if (field.name === "email" && !field.validity.valid) {
      errors.push("Informe um endereço de e-mail válido.");
    }
    if (field.name === "cnpj" && !cnpjIsValid(value)) {
      errors.push("Informe um CNPJ válido.");
    }
    if (field.name === "postal_code" && !/^[0-9]{5}-?[0-9]{3}$/.test(value)) {
      errors.push("Informe um CEP com 8 dígitos, como 01001-000.");
    }
    if (field instanceof HTMLSelectElement && !field.validity.valid) {
      errors.push("Selecione uma UF válida.");
    }
    if (field.name === "phone") {
      const isPhoneValid = phoneInput
        ? phoneInput.isValidNumber()
        : /^\+[1-9]\d{7,14}$/.test(value);
      if (!isPhoneValid) errors.push("Informe um telefone válido.");
    }
    if (field.name === "password1") {
      const rules = passwordRules(value);
      if (!rules.length) errors.push("Esta senha é muito curta. Ela precisa conter pelo menos 12 caracteres.");
      if (!rules.numeric) errors.push("Esta senha é inteiramente numérica.");
      if (!rules.personal) errors.push("A senha é muito parecida com seu nome ou e-mail.");
    }
    if (field.name === "password2" && value !== (form.elements.namedItem("password1")?.value ?? "")) {
      errors.push("As duas senhas não coincidem.");
    }
    return errors;
  };

  const validateAllFields = () => {
    clearSignupAlert();
    const invalidFields = validationFields
      .map((field) => ({ field, errors: validateField(field) }))
      .filter(({ field, errors }) => {
        showFieldError(field, errors);
        return errors.length;
      });
    return invalidFields;
  };

  const focusFirstInvalidField = (invalidFields) => {
    const firstField = invalidFields[0]?.field;
    if (!firstField) return;
    const index = steps.findIndex((step) => step.contains(firstField));
    if (index >= 0) showStep(index, false);
    signupAlert?.scrollIntoView({ behavior: "smooth", block: "center" });
    firstField.focus({ preventScroll: true });
  };

  const showBackendErrors = (payload) => {
    const errors = payload.errors ?? {};
    const invalidFields = Object.entries(errors)
      .map(([name, messages]) => ({
        field: form.elements.namedItem(name),
        errors: Array.isArray(messages) ? messages : [messages],
      }))
      .filter(({ field }) =>
        field instanceof HTMLInputElement || field instanceof HTMLTextAreaElement || field instanceof HTMLSelectElement,
      );

    invalidFields.forEach(({ field, errors: messages }) => showFieldError(field, messages));
    const nonFieldErrors = Array.isArray(payload.non_field_errors)
      ? payload.non_field_errors
      : [];
    showSignupAlert(
      nonFieldErrors[0] || payload.error?.message ||
        "Revise os campos destacados antes de concluir o cadastro.",
    );
    focusFirstInvalidField(invalidFields);
  };

  const applyInputMask = (field) => {
    if (field.dataset.inputMask === "cnpj") {
      field.value = formatCnpj(field.value);
    }
    if (field.dataset.inputMask === "cep") {
      field.value = field.value.replace(/\D/g, "").slice(0, 8).replace(/^(\d{5})(\d)/, "$1-$2");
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
    // O formulário continua disponível sem armazenamento da sessão.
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

  const validateStep = (index) => {
    hasAttemptedSubmit = true;
    const invalid = validationFields.filter((field) => steps[index].contains(field))
      .map((field) => ({field, errors: validateField(field)}));
    invalid.forEach(({field, errors}) => showFieldError(field, errors));
    const errors = invalid.filter((item) => item.errors.length);
    if (errors.length) focusFirstInvalidField(errors);
    return !errors.length;
  };
  if (steps.length) {
    form.querySelector("[data-signup-progress]").hidden = false;
    form.querySelector("[data-signup-controls]").hidden = false;
    backButton?.addEventListener("click", () => showStep(Math.max(0, currentStep - 1)));
    nextButton?.addEventListener("click", () => {
      if (validateStep(currentStep)) showStep(currentStep + 1);
    });
    stepButtons.forEach((button, index) => button.addEventListener("click", () => {
      if (index <= currentStep) { showStep(index); return; }
      for (let i = currentStep; i < index; i++) {
        if (!validateStep(i)) return;
      }
      showStep(index);
    }));
    const initialError = steps.findIndex((step) => step.querySelector(".is-invalid"));
    showStep(Math.max(0, initialError), false);
  }

  const cepField = form.elements.namedItem("postal_code");
  const cepStatus = form.querySelector("[data-postal-code-status]");
  let cepController;
  let cepTimer;
  let cepSequence = 0;
  const lookupCep = async () => {
    if (!cepField || !cepStatus || !form.dataset.postalCodeUrl) return;
    const cep = cepField.value.replace(/\D/g, "");
    if (!/^[0-9]{5}-?[0-9]{3}$/.test(cepField.value)) return;
    const sequence = ++cepSequence;
    cepController?.abort();
    cepController = new AbortController();
    const controller = cepController;
    const snapshot = Object.fromEntries(addressNames.map((name) => [name, form.elements.namedItem(name)?.value]));
    cepStatus.textContent = "Buscando endereço…";
    const timeout = setTimeout(() => controller.abort(), 6500);
    try {
      const response = await fetch(`${form.dataset.postalCodeUrl}?cep=${cep}`, {
        signal: controller.signal, credentials: "same-origin", headers: {Accept: "application/json"},
      });
      const data = await response.json();
      if (sequence !== cepSequence || cepField.value.replace(/\D/g, "") !== cep) return;
      if (!response.ok) { cepStatus.textContent = data.message || "Confira o CEP ou preencha o endereço manualmente."; return; }
      ["street", "district", "city", "state"].forEach((name) => {
        const field = form.elements.namedItem(name);
        if (field && field.value === snapshot[name] && typeof data[name] === "string" && data[name]) {
          field.value = data[name];
          showFieldError(field, validateField(field));
        }
      });
      saveDraft();
      cepStatus.textContent = "Endereço encontrado. Revise os dados e complete o número e o complemento.";
    } catch {
      if (sequence === cepSequence) cepStatus.textContent = "Não foi possível consultar o CEP. Preencha o endereço manualmente.";
    } finally { clearTimeout(timeout); }
  };
  cepField?.addEventListener("input", () => {
    clearTimeout(cepTimer);
    ++cepSequence;
    cepController?.abort();
    if (cepStatus) cepStatus.textContent = "";
    cepTimer = setTimeout(lookupCep, 350);
  });
  cepField?.addEventListener("blur", () => {
    clearTimeout(cepTimer);
    if (cepField.value) showFieldError(cepField, validateField(cepField));
    lookupCep();
  });

  phoneField?.addEventListener("countrychange", saveDraft);
  validationFields.forEach((field) => {
    const eventName = field.name === "terms_accepted" ? "change" : "input";
    field.addEventListener(eventName, () => {
      const isPasswordField = field.name === "password1" || field.name === "password2";
      if (isPasswordField) {
        showFieldError(field, field.value ? validateField(field) : []);
      } else if (hasAttemptedSubmit || field.classList.contains("is-invalid")) {
        showFieldError(field, validateField(field));
      }

      if (field.name === "password1") {
        const passwordConfirmation = form.elements.namedItem("password2");
        if (passwordConfirmation instanceof HTMLInputElement) {
          showFieldError(
            passwordConfirmation,
            passwordConfirmation.value ? validateField(passwordConfirmation) : [],
          );
        }
      }
    });
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (isSubmitting) return;
    if (steps.length && currentStep < steps.length - 1) {
      if (validateStep(currentStep)) showStep(currentStep + 1);
      return;
    }
    hasAttemptedSubmit = true;
    if (phoneInput && phoneField instanceof HTMLInputElement && phoneField.value.trim()) {
      phoneField.value = phoneInput.getNumber();
    }

    const invalidFields = validateAllFields();
    if (invalidFields.length) {
      showSignupAlert("Revise os campos destacados antes de concluir o cadastro.");
      focusFirstInvalidField(invalidFields);
      return;
    }

    submitButton?.setAttribute("aria-busy", "true");
    isSubmitting = true;
    if (submitButton instanceof HTMLButtonElement) submitButton.disabled = true;
    try {
      const response = await fetch(form.action || window.location.href, {
        method: "POST",
        body: new FormData(form),
        credentials: "same-origin",
        headers: {
          Accept: "application/json",
          "X-Requested-With": "XMLHttpRequest",
        },
      });
      const payload = await response.json();
      if (response.ok && payload.redirect_url) {
        sessionStorage.removeItem(storageKey);
        window.location.assign(payload.redirect_url);
        return;
      }
      showBackendErrors(payload);
    } catch {
      showSignupAlert("Não foi possível validar o cadastro agora. Verifique sua conexão e tente novamente.");
      signupAlert?.focus();
    } finally {
      isSubmitting = false;
      submitButton?.removeAttribute("aria-busy");
      if (submitButton instanceof HTMLButtonElement) submitButton.disabled = false;
    }
  });
})();
