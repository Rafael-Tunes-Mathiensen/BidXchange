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
    "other_supplier_category",
    "password1",
    "password2",
    "terms_accepted",
  ];
  // O grupo de categorias é validado como um único campo.
  const categoryGroup = form.querySelector('[data-supplier-categories] [role="group"]');
  const categoryInputs = categoryGroup
    ? Array.from(categoryGroup.querySelectorAll('input[name="supplier_categories"]'))
    : [];
  const otherToggle = form.querySelector("[data-supplier-other-toggle]");
  const otherField = form.elements.namedItem("other_supplier_category");
  const isFormControl = (field) =>
    field instanceof HTMLInputElement || field instanceof HTMLTextAreaElement || field instanceof HTMLSelectElement;
  const fieldByName = (name) =>
    name === "supplier_categories" ? categoryGroup : form.elements.namedItem(name);
  const isValidationTarget = (field) => isFormControl(field) || (field !== null && field === categoryGroup);
  const validationFields = validationFieldNames
    .map((name) => form.elements.namedItem(name))
    .filter(isFormControl);
  if (categoryGroup) {
    const otherIndex = validationFields.indexOf(otherField);
    validationFields.splice(otherIndex === -1 ? validationFields.length : otherIndex, 0, categoryGroup);
  }
  const detailsStep = form.querySelector('[data-signup-step="details"]');
  const confirmStep = form.querySelector('[data-signup-step="confirm"]');
  const nextButton = form.querySelector("[data-signup-next]");
  const backButton = form.querySelector("[data-signup-back]");
  const usesSteps = Boolean(categoryGroup && detailsStep && confirmStep && nextButton);
  const stepTitle = document.querySelector("[data-signup-title]");
  const stepDescription = document.querySelector("[data-signup-description]");
  let phoneInput = null;
  let hasAttemptedSubmit = false;
  let isSubmitting = false;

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
    const isPasswordField = field.name === "password1" || field.name === "password2";
    const list = isPasswordField ? document.createElement("ul") : null;
    if (list) {
      list.className = "field-error mb-0 ps-3 d-grid gap-1";
      feedback?.append(list);
    }
    messages.forEach((message) => {
      const error = document.createElement(isPasswordField ? "li" : "p");
      if (!isPasswordField) error.className = "field-error";
      error.dataset.fieldErrorFor = field.id;
      error.textContent = message;
      (list || feedback)?.append(error);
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

  const otherIsSelected = () => otherToggle instanceof HTMLInputElement && otherToggle.checked;

  const validateField = (field) => {
    if (field === categoryGroup) {
      return categoryInputs.some((input) => input.checked) || otherIsSelected()
        ? []
        : ["Selecione ao menos uma categoria ou descreva outra em Outros."];
    }
    const value = field.name.startsWith("password") ? field.value : field.value.trim();
    const errors = [];

    if (field.name === "other_supplier_category") {
      if (otherIsSelected() && !value) {
        errors.push("Descreva o produto ou serviço que sua empresa oferece.");
      }
      return errors;
    }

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
      if (!rules.length) errors.push("Use pelo menos 12 caracteres.");
      if (!rules.numeric) errors.push("Inclua letras ou símbolos; evite usar apenas números.");
      if (!rules.personal) errors.push("Escolha uma senha diferente do seu nome e e-mail.");
    }
    if (field.name === "password2" && value !== (form.elements.namedItem("password1")?.value ?? "")) {
      errors.push("As duas senhas não coincidem.");
    }
    return errors;
  };

  const validateFields = (targets) => {
    clearSignupAlert();
    const invalidFields = targets
      .map((field) => ({ field, errors: validateField(field) }))
      .filter(({ field, errors }) => {
        showFieldError(field, errors);
        return errors.length;
      });
    return invalidFields;
  };
  const validateAllFields = () => validateFields(validationFields);

  const showStep = (step, { focus = false } = {}) => {
    if (!usesSteps) return;
    [detailsStep, confirmStep].forEach((panel) => {
      panel.hidden = panel !== step;
    });
    document.querySelectorAll("[data-signup-step-indicator]").forEach((indicator) => {
      const isCurrent = indicator.dataset.signupStepIndicator === step.dataset.signupStep;
      indicator.classList.toggle("is-current", isCurrent);
      if (isCurrent) indicator.setAttribute("aria-current", "step");
      else indicator.removeAttribute("aria-current");
    });
    if (stepTitle && step.dataset.stepTitle) stepTitle.textContent = step.dataset.stepTitle;
    if (stepDescription && step.dataset.stepDescription) {
      stepDescription.textContent = step.dataset.stepDescription;
    }
    if (focus && stepTitle) {
      stepTitle.focus({ preventScroll: true });
      stepTitle.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  };

  const focusFirstInvalidField = (invalidFields) => {
    const firstField = invalidFields[0]?.field;
    if (!firstField) return;
    if (usesSteps) showStep(detailsStep.contains(firstField) ? detailsStep : confirmStep);
    const target = firstField === categoryGroup ? categoryInputs[0] || otherToggle : firstField;
    target?.focus({ preventScroll: true });
    firstField.scrollIntoView({ behavior: "smooth", block: "center" });
  };

  const showBackendErrors = (payload) => {
    const errors = payload.errors ?? {};
    const invalidFields = Object.entries(errors)
      .map(([name, messages]) => ({
        field: fieldByName(name),
        errors: Array.isArray(messages) ? messages : [messages],
      }))
      .filter(({ field }) => isValidationTarget(field))
      .sort((first, second) => validationFields.indexOf(first.field) - validationFields.indexOf(second.field));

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
    if (Array.isArray(draft?.supplier_categories) && !categoryInputs.some((input) => input.checked)) {
      categoryInputs.forEach((input) => {
        input.checked = draft.supplier_categories.includes(input.value);
      });
    }
    if (otherToggle instanceof HTMLInputElement && draft?.has_other_supplier_category === true && !otherToggle.checked) {
      otherToggle.checked = true;
      otherToggle.dispatchEvent(new Event("change"));
    }
    if (otherField instanceof HTMLInputElement && !otherField.value && typeof draft?.other_supplier_category === "string") {
      otherField.value = draft.other_supplier_category;
    }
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
    if (categoryGroup) {
      draft.supplier_categories = categoryInputs.filter((input) => input.checked).map((input) => input.value);
      draft.has_other_supplier_category = otherIsSelected();
      draft.other_supplier_category = otherField instanceof HTMLInputElement ? otherField.value : "";
    }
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
  categoryGroup?.addEventListener("change", saveDraft);
  otherField?.addEventListener("input", saveDraft);
  otherToggle?.addEventListener("change", () => {
    // Ao marcar Outros, o campo recém-revelado só mostra erro após um envio.
    if (otherField instanceof HTMLInputElement && otherField.classList.contains("is-invalid")) {
      showFieldError(otherField, validateField(otherField));
    }
  });

  const continueToConfirmation = () => {
    hasAttemptedSubmit = true;
    if (phoneInput && phoneField instanceof HTMLInputElement && phoneField.value.trim()) {
      phoneField.value = phoneInput.getNumber();
    }
    const invalidFields = validateFields(validationFields.filter((field) => detailsStep.contains(field)));
    if (invalidFields.length) {
      showSignupAlert("Revise os campos destacados antes de continuar.");
      focusFirstInvalidField(invalidFields);
      return;
    }
    saveDraft();
    showStep(confirmStep, { focus: true });
  };

  if (usesSteps) {
    nextButton.hidden = false;
    if (backButton) backButton.hidden = false;
    nextButton.addEventListener("click", continueToConfirmation);
    backButton?.addEventListener("click", () => {
      clearSignupAlert();
      showStep(detailsStep, { focus: true });
    });
    // Um envio sem JavaScript pode voltar com erros somente na última etapa.
    const startsOnConfirmation =
      !detailsStep.querySelector("[data-field-error-for]") &&
      confirmStep.querySelector("[data-field-error-for]");
    showStep(startsOnConfirmation ? confirmStep : detailsStep);
  }
  validationFields.forEach((field) => {
    const eventName = field.name === "terms_accepted" ? "change" : "input";
    field.addEventListener(eventName, () => {
      const isPasswordField = field.name === "password1" || field.name === "password2";
      if (isPasswordField) {
        showFieldError(field, field.value ? validateField(field) : []);
      } else if (hasAttemptedSubmit || field.classList.contains("is-invalid")) {
        showFieldError(field, validateField(field));
      }

      if (field.name === "full_name" || field.name === "email") {
        const password = form.elements.namedItem("password1");
        if (password?.value) showFieldError(password, validateField(password));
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
    // Enter em um campo da etapa de dados avança em vez de enviar o cadastro.
    if (usesSteps && !detailsStep.hidden) {
      continueToConfirmation();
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
