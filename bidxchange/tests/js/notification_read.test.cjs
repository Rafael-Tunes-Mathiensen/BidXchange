const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { test } = require("node:test");
const { JSDOM } = require("jsdom");

const source = fs.readFileSync(
  path.join(__dirname, "../../static/bidxchange/js/realtime.js"), "utf8",
);
const bootstrap = fs.readFileSync(
  path.join(__dirname, "../../../static/ui/vendor/bootstrap/bootstrap.min.js"), "utf8",
);

async function workspace({ token = "masked-csrf-token" } = {}) {
  const dom = new JSDOM(`<!doctype html><body data-realtime-enabled="true">
    <div class="workspace-shell"></div>
    <form action="/conta/sair/" method="post">${token
      ? `<input type="hidden" name="csrfmiddlewaretoken" value="${token}">` : ""}</form>
    <section class="notification-list"><div class="empty-state">Tudo em dia</div></section>
  </body>`, { url: "https://bidxchange.example/instituicao/notificacoes/", runScripts: "outside-only" });
  const { window } = dom;
  await new Promise((resolve) => window.addEventListener("DOMContentLoaded", resolve));
  let socket;
  window.WebSocket = class extends window.EventTarget {
    constructor() {
      super();
      this.readyState = window.WebSocket.CONNECTING;
      socket = this;
    }
    close() { this.readyState = window.WebSocket.CLOSED; }
  };
  window.WebSocket.CONNECTING = 0;
  window.WebSocket.OPEN = 1;
  window.WebSocket.CLOSED = 3;
  window.eval(bootstrap);
  window.eval(source);
  window.document.dispatchEvent(new window.Event("DOMContentLoaded"));
  return {
    dom,
    document: window.document,
    notify(url) {
      socket.dispatchEvent(new window.MessageEvent("message", { data: JSON.stringify({
        type: "notification.created", kind: "team.updated", url,
        title: "<img src=x onerror=alert(1)>", description: "Atualização da equipe",
        created_at: "2026-09-04T20:00:00Z",
      }) }));
    },
  };
}

test("notificações e toast usam POST com CSRF e botões separados", async () => {
  const { dom, document, notify } = await workspace();
  try {
    notify("/instituicao/notificacoes/123/abrir/");
    const item = document.querySelector("form.notification-item.is-unread");
    const notice = document.querySelector(".realtime-notice");
    const toastForm = notice.querySelector("form");
    for (const form of [item, toastForm]) {
      assert.equal(form.method, "post");
      assert.equal(form.action, "https://bidxchange.example/instituicao/notificacoes/123/abrir/");
      assert.equal(form.elements.csrfmiddlewaretoken.value, "masked-csrf-token");
      assert.ok(form.querySelector('button[type="submit"]'));
      assert.equal(form.querySelector("a, img, button button"), null);
    }
    assert.equal(document.querySelector(".empty-state"), null);
    assert.match(item.textContent, /Não lida/);
    const dismiss = notice.querySelector('button[aria-label="Dispensar atualização"]');
    assert.equal(dismiss.parentElement, notice);
    assert.equal(dismiss.dataset.bsDismiss, "alert");
    dismiss.click();
    assert.equal(document.querySelector(".realtime-notice"), null);
    assert.ok(document.querySelector(".notification-item"));
  } finally { dom.window.close(); }
});

test("não envia token para destinos externos, inválidos ou com credenciais", async () => {
  const { dom, document, notify } = await workspace();
  try {
    for (const url of [
      "https://external.example/", "//external.example/", "javascript:alert(1)",
      "http://bidxchange.example/", "https://user:secret@bidxchange.example/",
      "https://[", "",
    ]) {
      notify(url);
    }
    assert.equal(document.querySelector(".notification-item"), null);
    assert.equal(document.querySelector(".realtime-notice form, .realtime-notice a"), null);
    assert.ok(document.querySelector(".empty-state"));
    assert.equal(document.querySelectorAll('[name="csrfmiddlewaretoken"]').length, 1);
  } finally { dom.window.close(); }
});

test("sem token disponível mantém aviso textual sem formulário desprotegido", async () => {
  const { dom, document, notify } = await workspace({ token: "" });
  try {
    notify("/instituicao/notificacoes/123/abrir/");
    assert.equal(document.querySelector(".notification-item"), null);
    assert.equal(document.querySelector(".realtime-notice form"), null);
    assert.ok(document.querySelector(".realtime-notice"));
  } finally { dom.window.close(); }
});
