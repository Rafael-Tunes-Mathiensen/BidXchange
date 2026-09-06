"use strict";

(() => {
  const motionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  let reducedMotion = motionQuery.matches;
  const motionObservers = new Set();

  document.documentElement.classList.add("js-enhanced");

  const handleMotionChange = (event) => {
    reducedMotion = event.matches;
    if (!reducedMotion) return;
    motionObservers.forEach((observer) => observer.disconnect());
    motionObservers.clear();
    document
      .querySelectorAll(".reveal-item")
      .forEach((element) => element.classList.add("is-revealed"));
    document
      .querySelectorAll(".interaction-ripple")
      .forEach((ripple) => ripple.remove());
  };
  if (typeof motionQuery.addEventListener === "function") {
    motionQuery.addEventListener("change", handleMotionChange);
  } else {
    motionQuery.addListener(handleMotionChange);
  }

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

  const setupScrollFeedback = () => {
    const progress = document.createElement("div");
    progress.className = "scroll-progress";
    progress.setAttribute("aria-hidden", "true");
    progress.innerHTML = "<span></span>";
    document.body.appendChild(progress);

    const topbar = document.querySelector(".workspace-topbar, .site-header");
    const update = throttleFrame(() => {
      const available = document.documentElement.scrollHeight - window.innerHeight;
      const ratio = available > 0 ? Math.min(window.scrollY / available, 1) : 0;
      progress.style.setProperty("--scroll-progress", ratio);
      progress.hidden = available < 80;
      topbar?.classList.toggle("is-scrolled", window.scrollY > 10);
    });

    update();
    window.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update, { passive: true });
  };

  const setupRevealAnimations = () => {
    const selector = [
      ".page-heading",
      ".section-heading",
      ".summary-strip > div",
      ".dashboard-primary",
      ".priority-panel",
      ".data-surface",
      ".form-surface",
      ".detail-section",
      ".profile-aside",
      ".activity-panel",
      ".team-notice",
      ".team-management",
      ".chat-layout",
      ".poll-option",
      ".notification-item",
      ".empty-state",
      ".auth-panel",
      ".auth-form-card",
      ".auth-role",
    ].join(",");
    const candidates = [...document.querySelectorAll(selector)];
    const elements = candidates.filter(
      (element) =>
        !candidates.some(
          (candidate) => candidate !== element && candidate.contains(element),
        ),
    );

    elements.forEach((element, index) => {
      element.classList.add("reveal-item");
      element.style.setProperty("--reveal-delay", `${(index % 6) * 55}ms`);
    });

    if (reducedMotion || !("IntersectionObserver" in window)) {
      elements.forEach((element) => element.classList.add("is-revealed"));
      return;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          entry.target.classList.add("is-revealed");
          observer.unobserve(entry.target);
        });
      },
      { rootMargin: "0px 0px -4%", threshold: 0.01 },
    );
    motionObservers.add(observer);
    elements.forEach((element) => observer.observe(element));
  };

  const setupMetricCounters = () => {
    const metrics = [...document.querySelectorAll(".summary-strip strong")].filter(
      (element) => /^\d{1,6}$/.test(element.textContent.trim()),
    );
    if (reducedMotion || metrics.length === 0) return;

    const formatter = new Intl.NumberFormat("pt-BR");
    const animate = (element) => {
      const target = Number(element.textContent.trim());
      const duration = 720;
      const startedAt = performance.now();
      const tick = (now) => {
        if (reducedMotion) {
          element.textContent = formatter.format(target);
          return;
        }
        const progress = Math.min((now - startedAt) / duration, 1);
        const eased = 1 - (1 - progress) ** 3;
        element.textContent = formatter.format(Math.round(target * eased));
        if (progress < 1) window.requestAnimationFrame(tick);
      };
      window.requestAnimationFrame(tick);
    };

    if (!("IntersectionObserver" in window)) {
      metrics.forEach(animate);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          animate(entry.target);
          observer.unobserve(entry.target);
        });
      },
      { threshold: 0.65 },
    );
    metrics.forEach((metric) => observer.observe(metric));
  };

  const setupRipples = () => {
    const interactiveSelector = [
      ".button",
      ".row-action:not(:disabled)",
      ".workspace-nav a",
      ".desktop-nav a",
      ".auth-role",
      ".thread-item",
    ].join(",");

    document.addEventListener("pointerdown", (event) => {
      if (reducedMotion) return;
      if (event.button !== 0) return;
      const target = event.target.closest(interactiveSelector);
      if (!target) return;
      const bounds = target.getBoundingClientRect();
      const ripple = document.createElement("span");
      ripple.className = "interaction-ripple";
      ripple.style.left = `${event.clientX - bounds.left}px`;
      ripple.style.top = `${event.clientY - bounds.top}px`;
      target.appendChild(ripple);
      ripple.addEventListener("animationend", () => ripple.remove(), {
        once: true,
      });
      window.setTimeout(() => ripple.remove(), 900);
    });
  };

  const setupSurfaceLighting = () => {
    if (!window.matchMedia("(pointer: fine)").matches) return;
    const surfaces = document.querySelectorAll(
      ".summary-strip > div, .detail-section, .priority-panel, .activity-panel, " +
        ".profile-aside, .auth-role, .poll-option, .empty-state__icon",
    );

    surfaces.forEach((surface) => {
      surface.classList.add("interactive-surface");
      surface.addEventListener(
        "pointermove",
        throttleFrame((event) => {
          if (reducedMotion) return;
          const bounds = surface.getBoundingClientRect();
          surface.style.setProperty("--pointer-x", `${event.clientX - bounds.left}px`);
          surface.style.setProperty("--pointer-y", `${event.clientY - bounds.top}px`);
        }),
        { passive: true },
      );
    });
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
        form.dataset.submitting = "true";
        const submitter =
          event.submitter ||
          form.querySelector('button[type="submit"], input[type="submit"]');
        submitter?.classList.add("is-submitting");
        submitter?.setAttribute("aria-busy", "true");
      });
    });

    window.addEventListener("pageshow", () => {
      document.querySelectorAll('form[data-submitting="true"]').forEach((form) => {
        delete form.dataset.submitting;
        form.querySelectorAll(".is-submitting").forEach((submitter) => {
          submitter.classList.remove("is-submitting");
          submitter.removeAttribute("aria-busy");
        });
      });
    });
  };

  const setupFlashMessages = () => {
    document.querySelectorAll(".flash-stack > *").forEach((message) => {
      if (message.querySelector(".flash-dismiss")) return;
      const dismiss = document.createElement("button");
      dismiss.type = "button";
      dismiss.className = "flash-dismiss";
      dismiss.setAttribute("aria-label", "Fechar mensagem");
      dismiss.innerHTML =
        '<svg class="ui-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="m6 6 12 12M18 6 6 18" /></svg>';
      dismiss.addEventListener("click", () => {
        message.classList.add("is-dismissing");
        window.setTimeout(() => message.remove(), reducedMotion ? 0 : 220);
      });
      message.appendChild(dismiss);
    });
  };

  const setupMenus = () => {
    const menus = [...document.querySelectorAll("details.mobile-menu, details.workspace-mobile-menu")];
    if (menus.length === 0) return;

    document.addEventListener("click", (event) => {
      menus.forEach((menu) => {
        if (menu.open && !menu.contains(event.target)) menu.open = false;
      });
    });
    document.addEventListener("keydown", (event) => {
      if (event.key !== "Escape") return;
      menus.forEach((menu) => {
        if (!menu.open) return;
        menu.open = false;
        menu.querySelector("summary")?.focus();
      });
    });
    menus.forEach((menu) => {
      const summary = menu.querySelector("summary");
      summary?.setAttribute("aria-label", "Menu de navegação");
      summary?.setAttribute("aria-expanded", String(menu.open));
      menu.addEventListener("toggle", () => {
        summary?.setAttribute("aria-expanded", String(menu.open));
      });
      menu.querySelectorAll("a").forEach((link) => {
        link.addEventListener("click", () => {
          menu.open = false;
        });
      });
    });
  };

  const setupSiteHeaderNavigation = () => {
    const menuButton = document.querySelector(".site-header .menu-toggle");
    const navigation = document.querySelector(".site-header .navigation");
    if (!menuButton || !navigation) return;

    const desktopQuery = window.matchMedia("(min-width: 621px)");
    let focusBeforeMenu = null;
    const menuIsOpen = () => navigation.classList.contains("open");
    const menuFocusables = () =>
      [
        menuButton,
        ...navigation.querySelectorAll(
          'a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])',
        ),
      ].filter(Boolean);

    const closeNavigation = ({ restoreFocus = true } = {}) => {
      if (!menuIsOpen()) return;
      navigation.classList.remove("open");
      document.body.classList.remove("menu-open");
      menuButton.setAttribute("aria-expanded", "false");
      menuButton.setAttribute("aria-label", "Abrir menu");
      if (restoreFocus && focusBeforeMenu instanceof HTMLElement) {
        focusBeforeMenu.focus();
      }
      focusBeforeMenu = null;
    };

    const openNavigation = () => {
      if (menuIsOpen()) return;
      focusBeforeMenu = document.activeElement;
      navigation.classList.add("open");
      document.body.classList.add("menu-open");
      menuButton.setAttribute("aria-expanded", "true");
      menuButton.setAttribute("aria-label", "Fechar menu");
      window.requestAnimationFrame(() => navigation.querySelector("a")?.focus());
    };

    menuButton.addEventListener("click", () => {
      if (menuIsOpen()) closeNavigation();
      else openNavigation();
    });

    navigation.addEventListener("click", (event) => {
      if (event.target.closest("a")) closeNavigation({ restoreFocus: false });
    });

    document.addEventListener("keydown", (event) => {
      if (!menuIsOpen()) return;
      if (event.key === "Escape") {
        event.preventDefault();
        closeNavigation();
        return;
      }
      if (event.key !== "Tab") return;

      const focusables = menuFocusables();
      const first = focusables[0];
      const last = focusables.at(-1);
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last?.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first?.focus();
      }
    });

    const handleDesktopChange = (event) => {
      if (event.matches) closeNavigation({ restoreFocus: false });
    };
    if (typeof desktopQuery.addEventListener === "function") {
      desktopQuery.addEventListener("change", handleDesktopChange);
    } else {
      desktopQuery.addListener(handleDesktopChange);
    }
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
      setupScrollFeedback,
      setupRevealAnimations,
      setupMetricCounters,
      setupRipples,
      setupSurfaceLighting,
      setupDestructiveConfirmations,
      setupFormFeedback,
      setupFlashMessages,
      setupMenus,
      setupSiteHeaderNavigation,
      setupNavigationState,
      setupTextareasAndMessages,
      setupErrorFocus,
      setupRelativeTimes,
      setupNotificationFilters,
      setupUnitSelection,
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
