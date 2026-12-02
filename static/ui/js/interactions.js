"use strict";

(() => {
  document.documentElement.classList.add("js-enhanced");

  const throttleFrame = (callback) => {
    let scheduled = false;
    return (...args) => {
      if (scheduled) return;
      scheduled = true;
      window.requestAnimationFrame(() => {
        callback(...args);
        scheduled = false;
      });
    };
  };

  const setupDestructiveConfirmations = () => {
    document.querySelectorAll("form").forEach((form) => {
      form.addEventListener("submit", (event) => {
        const message =
          event.submitter?.dataset.confirmMessage || form.dataset.confirmMessage;
        if (!message || window.confirm(message)) return;
        event.preventDefault();
        event.stopImmediatePropagation();
      });
    });
  };

  const setupFormFeedback = () => {
    const fields = document.querySelectorAll("input, select, textarea");
    const update = (field) => {
      const group = field.closest(".field-group, .auth-field");
      if (!group) return;
      const hasValue = ["checkbox", "radio"].includes(field.type)
        ? Boolean(
            group.querySelector(
              'input[type="checkbox"]:checked, input[type="radio"]:checked',
            ),
          )
        : field.value.trim();
      group.classList.toggle("has-value", Boolean(hasValue));
    };

    fields.forEach((field) => {
      update(field);
      field.addEventListener("input", () => update(field));
      field.addEventListener("change", () => update(field));
      field.addEventListener("focus", () => {
        field.closest(".field-group, .auth-field")?.classList.add("is-focused");
      });
      field.addEventListener("blur", () => {
        field.closest(".field-group, .auth-field")?.classList.remove("is-focused");
      });
    });

    document.querySelectorAll("form").forEach((form) => {
      if ((form.getAttribute("method") || "").toLowerCase() === "dialog") return;
      form.addEventListener("submit", (event) => {
        if (event.defaultPrevented) return;
        if (!form.checkValidity()) return;
        if (form.dataset.submitting === "true") {
          event.preventDefault();
          return;
        }
        if (event.submitter?.hasAttribute("data-submit-download")) return;
        form.dataset.submitting = "true";
        const submitter =
          event.submitter ||
          form.querySelector('button[type="submit"], input[type="submit"]');
        submitter?.classList.add("is-submitting");
        submitter?.setAttribute("aria-busy", "true");
        if (submitter?.tagName === "BUTTON" && !submitter.querySelector("[data-submit-spinner]")) {
          const spinner = document.createElement("span");
          spinner.className = "spinner-border spinner-border-sm";
          spinner.dataset.submitSpinner = "true";
          spinner.setAttribute("aria-hidden", "true");
          submitter.appendChild(spinner);
        }
      });
    });

    window.addEventListener("pageshow", () => {
      document.querySelectorAll('form[data-submitting="true"]').forEach((form) => {
        delete form.dataset.submitting;
        form.querySelectorAll(".is-submitting").forEach((submitter) => {
          submitter.classList.remove("is-submitting");
          submitter.removeAttribute("aria-busy");
          submitter.querySelector("[data-submit-spinner]")?.remove();
        });
      });
    });
  };

  const setupBootstrapNavigation = () => {
    if (!window.bootstrap) return;
    document.querySelectorAll('[data-bs-toggle="offcanvas"]').forEach((trigger) => {
      const target = document.querySelector(trigger.dataset.bsTarget || trigger.getAttribute("href"));
      if (!target) return;
      target.addEventListener("show.bs.offcanvas", () => trigger.setAttribute("aria-expanded", "true"));
      target.addEventListener("hidden.bs.offcanvas", () => trigger.setAttribute("aria-expanded", "false"));
      target.addEventListener("click", (event) => {
        if (event.target.closest("a[href]")) bootstrap.Offcanvas.getInstance(target)?.hide();
      });
    });
  };

  const setupOrganizationSwitch = () => {
    document.querySelectorAll("[data-organization-switch]").forEach((select) => {
      select.addEventListener("change", () => select.form?.requestSubmit());
    });
  };

  const setupAlertFocus = () => {
    document.addEventListener("close.bs.alert", (event) => {
      if (!event.target.contains(document.activeElement)) return;
      const fallback = document.querySelector("main h1, main h2, main");
      if (!fallback) return;
      const hadTabindex = fallback.hasAttribute("tabindex");
      if (!hadTabindex) fallback.setAttribute("tabindex", "-1");
      fallback.focus({ preventScroll: true });
      if (!hadTabindex) fallback.addEventListener("blur", () => fallback.removeAttribute("tabindex"), { once: true });
    });
  };

  const setupNavigationState = () => {
    document
      .querySelectorAll(".workspace-nav a.is-active, .desktop-nav a[aria-current]")
      .forEach((link) => link.setAttribute("aria-current", "page"));
  };

  const setupTextareasAndMessages = () => {
    const resize = (textarea) => {
      textarea.style.height = "auto";
      textarea.style.height = `${Math.min(textarea.scrollHeight, 240)}px`;
      textarea.dataset.autosize = "true";
    };
    document
      .querySelectorAll("[data-message-composer] textarea, textarea[data-autosize]")
      .forEach((textarea) => {
        resize(textarea);
        textarea.addEventListener("input", () => resize(textarea));
      });

    const stream = document.querySelector("[data-message-stream]");
    if (stream) stream.scrollTop = stream.scrollHeight;
  };

  const setupErrorFocus = () => {
    const errors = [...document.querySelectorAll(".field-error")];
    errors.forEach((error, index) => {
      const field = error.dataset.fieldErrorFor
        ? document.getElementById(error.dataset.fieldErrorFor)
        : error
            .closest(".field-group, .auth-field")
            ?.querySelector("input, select, textarea");
      if (!field) return;
      if (!error.id) error.id = `field-error-${index + 1}`;
      const describedBy = new Set(
        (field.getAttribute("aria-describedby") || "").split(/\s+/).filter(Boolean),
      );
      describedBy.add(error.id);
      field.setAttribute("aria-describedby", [...describedBy].join(" "));
      field.setAttribute("aria-invalid", "true");
      field.classList.add("is-invalid");
    });
    const firstError = errors[0];
    const firstField = firstError?.dataset.fieldErrorFor
      ? document.getElementById(firstError.dataset.fieldErrorFor)
      : firstError
          ?.closest(".field-group, .auth-field")
          ?.querySelector("input, select, textarea");
    firstField?.focus({ preventScroll: false });
  };

  const setupRelativeTimes = () => {
    const times = [...document.querySelectorAll("time[data-relative-time]")];
    if (times.length === 0) return;
    const update = () => {
      const now = Date.now();
      times.forEach((time) => {
        const date = new Date(time.dateTime);
        if (Number.isNaN(date.getTime())) return;
        if (!time.title) time.title = time.textContent.trim();
        const minutes = Math.max(0, Math.floor((now - date.getTime()) / 60000));
        if (minutes < 1) time.textContent = "agora";
        else if (minutes < 60) time.textContent = `há ${minutes} min`;
        else if (minutes < 1440) time.textContent = `há ${Math.floor(minutes / 60)} h`;
        else if (minutes < 10080) time.textContent = `há ${Math.floor(minutes / 1440)} d`;
      });
    };
    update();
    window.setInterval(update, 60000);
  };

  const setupNotificationFilters = () => {
    const toolbar = document.querySelector("[data-notification-filters]");
    if (!toolbar) return;
    const buttons = [...toolbar.querySelectorAll("[data-notification-filter]")];
    const items = [...document.querySelectorAll(".notification-item")];
    const empty = document.querySelector("[data-notification-filter-empty]");

    buttons.forEach((button) => {
      button.addEventListener("click", () => {
        const showUnread = button.dataset.notificationFilter === "unread";
        let visible = 0;
        items.forEach((item) => {
          const show = !showUnread || item.classList.contains("is-unread");
          item.hidden = !show;
          visible += Number(show);
        });
        buttons.forEach((candidate) => {
          const active = candidate === button;
          candidate.classList.toggle("is-active", active);
          candidate.setAttribute("aria-pressed", String(active));
        });
        if (empty) empty.hidden = visible !== 0;
      });
    });
  };

  const setupUnitSelection = () => {
    const unit = document.querySelector("#id_unit");
    const custom = document.querySelector("[data-unit-custom]");
    if (!unit || !custom) return;
    const customInput = custom.querySelector("input");
    const sync = () => {
      const isOther = unit.value === "OTHER";
      custom.hidden = !isOther;
      if (customInput) customInput.required = isOther;
    };
    sync();
    unit.addEventListener("change", sync);
  };

  const setupSupportKind = () => {
    const kind = document.querySelector("#id_kind");
    const groups = [...document.querySelectorAll("[data-support-kind]")];
    if (!kind || groups.length === 0) return;
    const sync = () => {
      groups.forEach((group) => {
        group.hidden = group.dataset.supportKind !== kind.value;
      });
    };
    sync();
    kind.addEventListener("change", sync);
  };

  const setupPollVisualization = () => {
    const options = [...document.querySelectorAll(".poll-option[data-votes]")];
    if (options.length === 0) return;
    const total = options.reduce(
      (sum, option) => sum + Number(option.dataset.votes || 0),
      0,
    );
    options.forEach((option) => {
      const votes = Number(option.dataset.votes || 0);
      const share = total > 0 ? (votes / total) * 100 : 0;
      option.style.setProperty("--vote-share", `${share}%`);
      option.classList.add("has-vote-share");
    });
  };

  const setupTableScrollFeedback = () => {
    document.querySelectorAll(".table-scroll").forEach((scroller) => {
      const update = throttleFrame(() => {
        const scrollable = scroller.scrollWidth > scroller.clientWidth + 2;
        const atEnd =
          scroller.scrollLeft + scroller.clientWidth >= scroller.scrollWidth - 2;
        scroller.classList.toggle("is-scrollable", scrollable);
        scroller.classList.toggle("is-at-end", atEnd);
      });
      update();
      scroller.addEventListener("scroll", update, { passive: true });
      window.addEventListener("resize", update, { passive: true });
    });
  };

  document.addEventListener("DOMContentLoaded", () => {
    [
      setupDestructiveConfirmations,
      setupFormFeedback,
      setupBootstrapNavigation,
      setupOrganizationSwitch,
      setupAlertFocus,
      setupNavigationState,
      setupTextareasAndMessages,
      setupErrorFocus,
      setupRelativeTimes,
      setupNotificationFilters,
      setupUnitSelection,
      setupSupportKind,
      setupPollVisualization,
      setupTableScrollFeedback,
    ].forEach((setup) => {
      try {
        setup();
      } catch (error) {
        console.error(`Falha ao iniciar ${setup.name}:`, error);
      }
    });
    window.requestAnimationFrame(() => {
      document.documentElement.classList.add("page-is-ready");
    });
  });
})();
