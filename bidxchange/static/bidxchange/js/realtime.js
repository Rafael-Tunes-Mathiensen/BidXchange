"use strict";

(() => {
  const workspace = document.querySelector(".workspace-shell");
  const asyncForms = [...document.querySelectorAll("[data-async-form]")];
  const HEARTBEAT_INTERVAL = 25000;
  const HEARTBEAT_TIMEOUT = 10000;

  const markFormsAsDirty = () => {
    ["input", "change"].forEach((eventName) => {
      document.addEventListener(eventName, (event) => {
        const form = event.target.closest("form");
        if (form) form.dataset.dirty = "true";
      });
    });
  };

  const resetSubmittingState = (form) => {
    delete form.dataset.submitting;
    delete form.dataset.asyncSubmitting;
    form.querySelectorAll(".is-submitting").forEach((button) => {
      button.classList.remove("is-submitting");
      button.removeAttribute("aria-busy");
      button.querySelector("[data-submit-spinner]")?.remove();
      button.disabled = false;
    });
  };

  const setFormStatus = (form, message, tone = "danger", source = "") => {
    const status = form.querySelector("[data-form-status]");
    if (!status) return;
    status.hidden = !message;
    status.textContent = message;
    status.className = `alert alert-${tone}`;
    if (source) status.dataset.formStatusSource = source;
    else delete status.dataset.formStatusSource;
  };

  const clearServerErrors = (form) => {
    form.querySelectorAll("[data-field-errors]").forEach((container) => {
      container.replaceChildren();
    });
    form.querySelectorAll('[aria-invalid="true"]').forEach((field) => {
      field.removeAttribute("aria-invalid");
      field.classList.remove("is-invalid");
      const ids = (field.getAttribute("aria-describedby") || "")
        .split(/\s+/)
        .filter((id) => id && !id.startsWith("async-error-"));
      if (ids.length) field.setAttribute("aria-describedby", ids.join(" "));
      else field.removeAttribute("aria-describedby");
    });
    setFormStatus(form, "");
  };

  const renderServerErrors = (form, errors) => {
    clearServerErrors(form);
    let firstInvalidField = null;
    Object.entries(errors || {}).forEach(([fieldName, fieldErrors], fieldIndex) => {
      const messages = fieldErrors.map((error) => error.message).filter(Boolean);
      if (fieldName === "__all__") {
        setFormStatus(form, messages.join(" "));
        return;
      }
      const field = form.elements.namedItem(fieldName);
      const container = form.querySelector(`[data-field-errors="${fieldName}"]`);
      if (!field || !container) return;
      messages.forEach((message, errorIndex) => {
        const error = document.createElement("p");
        error.className = "field-error invalid-feedback d-block";
        error.id = `async-error-${fieldIndex}-${errorIndex}`;
        error.textContent = message;
        container.appendChild(error);
        const describedBy = new Set(
          (field.getAttribute("aria-describedby") || "").split(/\s+/).filter(Boolean),
        );
        describedBy.add(error.id);
        field.setAttribute("aria-describedby", [...describedBy].join(" "));
      });
      field.setAttribute("aria-invalid", "true");
      field.classList.add("is-invalid");
      firstInvalidField ||= field;
    });
    setFormStatus(form, "Revise os campos indicados antes de enviar.");
    form.dispatchEvent(new CustomEvent("form:errors", { detail: { errors } }));
    firstInvalidField?.focus();
  };

  const setupAsyncForms = () => {
    asyncForms.forEach((form) => {
      form.addEventListener(
        "invalid",
        () => {
          const status = form.querySelector("[data-form-status]");
          // Um erro local não substitui orientações do servidor ou da conexão.
          if (status && !status.hidden && status.dataset.formStatusSource !== "client-validation") return;
          setFormStatus(form, "Revise o campo indicado antes de enviar.", "danger", "client-validation");
        },
        true,
      );
      form.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (!form.checkValidity()) {
          form.reportValidity();
          resetSubmittingState(form);
          return;
        }
        if (form.dataset.asyncSubmitting === "true") return;

        clearServerErrors(form);
        form.dataset.asyncSubmitting = "true";
        const submitter = event.submitter || form.querySelector('[type="submit"]');
        if (submitter) {
          submitter.disabled = true;
          submitter.classList.add("is-submitting");
          submitter.setAttribute("aria-busy", "true");
        }
        setFormStatus(form, "Validando e enviando…", "info");

        try {
          const response = await fetch(form.action || window.location.href, {
            method: (form.method || "post").toUpperCase(),
            body: new FormData(form),
            headers: { Accept: "application/json" },
            credentials: "same-origin",
          });
          const payload = await response.json().catch(() => ({}));
          if (response.status === 422) {
            renderServerErrors(form, payload.errors);
            return;
          }
          if (!response.ok || !payload.ok) {
            const errorCode = payload.error?.code;
            setFormStatus(
              form,
              errorCode === "csrf_failed"
                ? "Sua sessão expirou ou o formulário ficou desatualizado. Seus dados continuam preenchidos: copie o que for importante, recarregue a página ou entre novamente e envie outra vez."
                : response.status === 403
                  ? "Sua conta não tem permissão para concluir esta ação."
                  : "Não foi possível enviar agora. Seus dados continuam preenchidos.",
            );
            return;
          }
          delete form.dataset.dirty;
          setFormStatus(form, "Proposta validada. Abrindo o registro…", "success");
          window.location.assign(payload.redirect_url);
        } catch (error) {
          setFormStatus(
            form,
            navigator.onLine
              ? "A conexão falhou. Tente novamente; seus dados foram preservados."
              : "Você está offline. Reconecte-se e tente novamente; nada foi apagado.",
          );
        } finally {
          resetSubmittingState(form);
        }
      });
    });
  };

  const ensureRealtimeStack = () => {
    let stack = document.querySelector("[data-realtime-stack]");
    if (stack) return stack;
    stack = document.createElement("div");
    stack.className = "realtime-stack";
    stack.dataset.realtimeStack = "";
    stack.setAttribute("aria-live", "polite");
    stack.setAttribute("aria-label", "Atualizações em tempo real");
    document.body.appendChild(stack);
    return stack;
  };

  const showRealtimeNotice = (message, url = "") => {
    const notice = document.createElement("div");
    notice.className = "realtime-notice alert alert-info alert-dismissible";
    const form = createNotificationForm(url);
    if (form) {
      const open = document.createElement("button");
      open.type = "submit";
      open.className = "realtime-notice__open";
      open.textContent = message;
      form.appendChild(open);
      notice.appendChild(form);
    } else {
      const copy = document.createElement("span");
      copy.textContent = message;
      notice.appendChild(copy);
    }
    const dismiss = document.createElement("button");
    dismiss.type = "button";
    dismiss.setAttribute("aria-label", "Dispensar atualização");
    dismiss.className = "btn-close";
    dismiss.dataset.bsDismiss = "alert";
    notice.appendChild(dismiss);
    ensureRealtimeStack().prepend(notice);
    // Keep actionable notices available until the user opens or dismisses them.
    // This also avoids removing keyboard focus on a timed notification.
  };

  const createNotificationForm = (url) => {
    if (!url) return null;
    let target;
    try {
      target = new URL(url, window.location.href);
    } catch {
      return null;
    }
    if (
      target.origin !== window.location.origin ||
      !["http:", "https:"].includes(target.protocol) ||
      target.username ||
      target.password
    ) {
      return null;
    }
    const token = document.querySelector('form input[name="csrfmiddlewaretoken"]');
    if (!token?.value) return null;
    const form = document.createElement("form");
    form.method = "post";
    form.action = target.href;
    const csrf = document.createElement("input");
    csrf.type = "hidden";
    csrf.name = "csrfmiddlewaretoken";
    csrf.value = token.value;
    form.appendChild(csrf);
    return form;
  };

  const updateNotificationBadge = () => {
    const link = document.querySelector(".topbar-notifications");
    if (!link) return;
    let badge = link.querySelector(".topbar-notifications__badge");
    if (!badge) {
      badge = document.createElement("span");
      badge.className = "topbar-notifications__badge";
      link.appendChild(badge);
    }
    const count = Number.parseInt(badge.textContent || "0", 10) + 1;
    badge.textContent = String(count);
    badge.setAttribute("aria-label", `${count} notificações não lidas`);
  };

  const prependNotification = (event) => {
    const list = document.querySelector(".notification-list");
    if (!list) return;
    const item = createNotificationForm(event.url);
    if (!item) return;
    list.querySelector(".empty-state")?.remove();
    item.className = "notification-item is-unread";
    const open = document.createElement("button");
    open.type = "submit";
    open.className = "notification-item__open list-group-item list-group-item-action";
    const dot = document.createElement("span");
    dot.className = "workspace-context__dot";
    dot.setAttribute("aria-hidden", "true");
    const unread = document.createElement("span");
    unread.className = "visually-hidden";
    unread.textContent = "Não lida.";
    const content = document.createElement("span");
    content.className = "notification-item__content";
    const title = document.createElement("strong");
    title.textContent = event.title;
    const description = document.createElement("span");
    description.className = "notification-item__description";
    description.textContent = event.description;
    content.append(title, description);
    const time = document.createElement("time");
    time.dateTime = event.created_at;
    time.textContent = "agora";
    open.append(dot, unread, content, time);
    item.appendChild(open);
    list.prepend(item);
  };

  const resourceFromNotification = (kind = "") => {
    if (kind.startsWith("proposal.")) return "proposals";
    if (kind.startsWith("quote.")) return "quotes";
    if (kind.startsWith("message.")) return "messages";
    return "";
  };

  const canRefreshRegion = (region) =>
    region.isConnected &&
    !region.matches('form[data-dirty="true"]') &&
    !region.querySelector('form[data-dirty="true"]') &&
    !region.contains(document.activeElement);

  const updateRegion = (region, replacement) => {
    const { scrollTop, scrollLeft } = region;
    const followLatestMessage =
      region.hasAttribute("data-message-stream") &&
      region.scrollHeight - region.clientHeight - scrollTop <= 2;
    region.replaceWith(replacement);
    replacement.scrollTop = followLatestMessage ? replacement.scrollHeight : scrollTop;
    replacement.scrollLeft = scrollLeft;
  };

  const refreshLiveRegions = async (resource) => {
    if (!resource) return;
    const regions = [...document.querySelectorAll("[data-live-resource]")].filter(
      (region) => region.dataset.liveResource.split(/\s+/).includes(resource),
    );
    const safeRegions = regions.filter(canRefreshRegion);
    if (safeRegions.length === 0) return;
    try {
      const response = await fetch(window.location.href, {
        headers: { "X-Realtime-Refresh": "1" },
        credentials: "same-origin",
      });
      if (!response.ok) return;
      const incoming = new DOMParser().parseFromString(await response.text(), "text/html");
      const replacements = [...incoming.querySelectorAll("[data-live-resource]")];
      safeRegions.forEach((region) => {
        // O usuário pode ter começado a editar enquanto a resposta era carregada.
        if (!canRefreshRegion(region)) return;
        const { liveId, liveResource } = region.dataset;
        const candidates = replacements.filter((candidate) =>
          liveId
            ? candidate.dataset.liveId === liveId
            : !candidate.dataset.liveId && candidate.dataset.liveResource === liveResource,
        );
        // Regiões antigas sem ID só são atualizadas quando o recurso é único.
        if (
          !liveId &&
          regions.filter((candidate) => candidate.dataset.liveResource === liveResource)
            .length !== 1
        ) return;
        if (candidates.length === 1) updateRegion(region, candidates[0]);
      });
    } catch (error) {
      // A notificação continua disponível mesmo se a atualização parcial falhar.
    }
  };

  const setupRealtime = () => {
    if (
      !workspace ||
      document.body.dataset.realtimeEnabled !== "true" ||
      !("WebSocket" in window)
    ) {
      return;
    }
    let retries = 0;
    let socket;
    let retryTimer;
    let heartbeatTimer;
    let heartbeatTimeout;
    let lastActivityAt = 0;
    let pageClosing = false;

    const isSocketOpen = () => socket?.readyState === WebSocket.OPEN;
    const clearHeartbeat = () => {
      window.clearTimeout(heartbeatTimer);
      window.clearTimeout(heartbeatTimeout);
      heartbeatTimer = undefined;
      heartbeatTimeout = undefined;
    };
    const scheduleHeartbeat = () => {
      window.clearTimeout(heartbeatTimer);
      heartbeatTimer = window.setTimeout(() => {
        if (!isSocketOpen()) return;
        socket.send(JSON.stringify({ type: "heartbeat" }));
        heartbeatTimeout = window.setTimeout(() => {
          if (isSocketOpen() && Date.now() - lastActivityAt >= HEARTBEAT_TIMEOUT) {
            socket.close(4000, "Heartbeat timeout");
          }
        }, HEARTBEAT_TIMEOUT);
      }, HEARTBEAT_INTERVAL);
    };

    const connect = () => {
      if (pageClosing || isSocketOpen() || socket?.readyState === WebSocket.CONNECTING) {
        return;
      }
      const protocol = window.location.protocol === "https:" ? "wss" : "ws";
      socket = new WebSocket(`${protocol}://${window.location.host}/ws/atualizacoes/`);
      socket.addEventListener("open", () => {
        retries = 0;
        lastActivityAt = Date.now();
        clearHeartbeat();
        scheduleHeartbeat();
        document.documentElement.dataset.realtime = "connected";
      });
      socket.addEventListener("message", (message) => {
        lastActivityAt = Date.now();
        window.clearTimeout(heartbeatTimeout);
        heartbeatTimeout = undefined;
        scheduleHeartbeat();
        const event = JSON.parse(message.data);
        if (event.type === "heartbeat") return;
        if (event.type === "notification.created") {
          updateNotificationBadge();
          prependNotification(event);
          showRealtimeNotice(event.title, event.url);
          refreshLiveRegions(resourceFromNotification(event.kind));
        } else if (event.type === "resource.changed") {
          showRealtimeNotice(event.message);
          refreshLiveRegions(event.resource);
        }
      });
      socket.addEventListener("close", (event) => {
        clearHeartbeat();
        document.documentElement.dataset.realtime = "disconnected";
        if (pageClosing || event.code === 4403) return;
        retries += 1;
        retryTimer = window.setTimeout(connect, Math.min(1000 * 2 ** retries, 30000));
      });
    };

    connect();
    window.addEventListener("pagehide", () => {
      pageClosing = true;
      window.clearTimeout(retryTimer);
      clearHeartbeat();
      socket?.close(1000);
    });
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState !== "visible" || pageClosing) return;
      if (!isSocketOpen()) {
        window.clearTimeout(retryTimer);
        connect();
        return;
      }
      if (Date.now() - lastActivityAt > HEARTBEAT_INTERVAL + HEARTBEAT_TIMEOUT) {
        socket.close(4000, "Stale connection");
      }
    });
  };

  document.addEventListener("DOMContentLoaded", () => {
    markFormsAsDirty();
    setupAsyncForms();
    setupRealtime();
  });
})();
