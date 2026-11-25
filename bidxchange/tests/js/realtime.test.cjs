// Execute com `node --test bidxchange/tests/js/realtime.test.cjs` e jsdom disponível.
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { test } = require("node:test");
const { JSDOM } = require("jsdom");

const root = resolve(__dirname, "../../..");
const source = readFileSync(resolve(root, "bidxchange/static/bidxchange/js/realtime.js"), "utf8");
const inbox = readFileSync(resolve(root, "templates/bidxchange/chat/inbox.html"), "utf8");
const settle = () => new Promise((done) => setImmediate(done));

const threads = (text) => `
  <section class="thread-list" data-live-id="chat-threads" data-live-resource="messages">
    <a href="/conversa/">${text}</a>
  </section>`;
const history = (text) => `
  <div class="message-stream" data-message-stream data-live-id="chat-history"
       data-live-resource="messages" data-test-height="1200" data-test-viewport="200">
    <article>${text}</article>
  </div>`;
const composer = '<form><textarea name="content"></textarea></form>';

async function browser(t, markup, { openSocket = false, controlledClock = false } = {}) {
  const dom = new JSDOM(`
    <body data-realtime-enabled="true"><main class="workspace-shell">${markup}</main></body>
  `, { url: "https://bidxchange.example/conversa/", runScripts: "outside-only" });
  t.after(() => {
    dom.window.dispatchEvent(new dom.window.Event("pagehide"));
    dom.window.close();
  });
  const { window } = dom;
  if (controlledClock) window.Date.now = () => Date.now();
  const sockets = [];
  window.WebSocket = class extends window.EventTarget {
    constructor() {
      super();
      this.readyState = window.WebSocket.CONNECTING;
      this.sent = [];
      sockets.push(this);
    }
    send(payload) { this.sent.push(payload); }
    close(code = 1000) {
      this.readyState = window.WebSocket.CLOSED;
      this.dispatchEvent(new window.CloseEvent("close", { code }));
    }
  };
  window.WebSocket.CONNECTING = 0;
  window.WebSocket.OPEN = 1;
  window.WebSocket.CLOSED = 3;
  // jsdom executa o DOM, mas não faz layout. Simule somente as medidas de rolagem.
  Object.defineProperties(window.HTMLElement.prototype, {
    scrollHeight: { get() { return Number(this.dataset.testHeight || 0); } },
    clientHeight: { get() { return Number(this.dataset.testViewport || 0); } },
  });
  window.eval(source);
  await settle();
  assert.equal(sockets.length, 1);
  if (openSocket) {
    sockets[0].readyState = window.WebSocket.OPEN;
    sockets[0].dispatchEvent(new window.Event("open"));
  }

  const emit = (resource) => sockets[0].dispatchEvent(new window.MessageEvent("message", {
    data: JSON.stringify({ type: "resource.changed", resource, message: "Atualizado" }),
  }));
  const refresh = async (response, resource = "messages") => {
    window.fetch = async () => ({ ok: true, text: async () => response });
    emit(resource);
    await settle();
  };
  return { window, document: window.document, emit, refresh, sockets };
}

test("envia heartbeat e aceita o retorno do servidor", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 100000 });
  const { window, sockets } = await browser(t, "", { controlledClock: true, openSocket: true });
  const socket = sockets[0];
  t.mock.timers.tick(24999);
  assert.equal(socket.sent.length, 0);
  t.mock.timers.tick(1);
  assert.deepEqual(JSON.parse(socket.sent.at(-1)), { type: "heartbeat" });
  socket.dispatchEvent(new window.MessageEvent("message", {
    data: JSON.stringify({ type: "heartbeat" }),
  }));
  t.mock.timers.tick(25000);
  assert.equal(socket.readyState, window.WebSocket.OPEN);
  assert.equal(socket.sent.length, 2);
  assert.equal(sockets.length, 1);
  assert.equal(window.document.documentElement.dataset.realtime, "connected");
});

test("heartbeat sem resposta encerra o socket e reconecta após o recuo", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 100000 });
  const { window, sockets, document } = await browser(t, "", { controlledClock: true, openSocket: true });
  t.mock.timers.tick(25000);
  assert.equal(sockets[0].sent.length, 1);
  t.mock.timers.tick(10000);
  assert.equal(sockets[0].readyState, window.WebSocket.CLOSED);
  assert.equal(document.documentElement.dataset.realtime, "disconnected");
  t.mock.timers.tick(1999);
  assert.equal(sockets.length, 1);
  t.mock.timers.tick(1);
  assert.equal(sockets.length, 2);
});

test("revogação de acesso e saída da página cancelam reconexão e heartbeat", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 100000 });
  const revoked = await browser(t, "", { controlledClock: true, openSocket: true });
  const leaving = await browser(t, "", { controlledClock: true, openSocket: true });
  revoked.sockets[0].close(4403);
  leaving.sockets[0].close(4000);
  leaving.window.dispatchEvent(new leaving.window.Event("pagehide"));
  t.mock.timers.tick(60000);
  for (const app of [revoked, leaving]) {
    assert.equal(app.sockets.length, 1);
    assert.equal(app.sockets[0].sent.length, 0);
    assert.equal(app.document.documentElement.dataset.realtime, "disconnected");
  }
});

test("o template associa lista e histórico a IDs distintos do mesmo recurso", () => {
  const dom = new JSDOM(inbox);
  try {
    const { document } = dom.window;
    assert.equal(document.querySelector(".thread-list").dataset.liveId, "chat-threads");
    assert.equal(document.querySelector(".message-stream").dataset.liveId, "chat-history");
    assert.equal(document.querySelectorAll('[data-live-resource="messages"]').length, 2);
  } finally {
    dom.window.close();
  }
});

test("atualiza lista e histórico separadamente, preservando o rascunho e seu foco", async (t) => {
  const { window, document, refresh } = await browser(t,
    threads("Conversa antiga") + history("Mensagem antiga") + composer);
  const draft = document.querySelector("textarea");
  draft.value = "Resposta em elaboração";
  draft.dispatchEvent(new window.Event("input", { bubbles: true }));
  draft.focus();
  draft.setSelectionRange(3, 9);

  // A ordem da resposta também não deve definir qual componente será substituído.
  await refresh(history("Mensagem nova") + threads("Conversa nova") + composer);

  assert.equal(document.querySelectorAll(".thread-list").length, 1);
  assert.equal(document.querySelectorAll(".message-stream").length, 1);
  assert.equal(document.querySelector(".thread-list a").textContent, "Conversa nova");
  assert.equal(document.querySelector(".message-stream article").textContent, "Mensagem nova");
  assert.equal(document.querySelector("textarea"), draft);
  assert.equal(draft.value, "Resposta em elaboração");
  assert.equal(document.activeElement, draft);
  assert.equal(draft.selectionStart, 3);
  assert.equal(draft.selectionEnd, 9);
});

test("preserva região focada sem impedir a atualização das outras", async (t) => {
  const { document, refresh } = await browser(t, threads("Antiga") + history("Antiga"));
  const link = document.querySelector(".thread-list a");
  link.focus();
  await refresh(threads("Nova") + history("Nova"));
  assert.equal(document.activeElement, link);
  assert.equal(document.querySelector(".thread-list a"), link);
  assert.equal(document.querySelector(".message-stream article").textContent, "Nova");
});

test("não substitui um formulário editado enquanto a resposta estava pendente", async (t) => {
  const markup = `<section data-live-id="editor" data-live-resource="quotes">${composer}</section>`;
  const { window, document, emit } = await browser(t, markup);
  let respond;
  window.fetch = () => new Promise((done) => { respond = done; });
  emit("quotes");
  assert.equal(typeof respond, "function");
  const draft = document.querySelector("textarea");
  draft.value = "Digitado durante a requisição";
  draft.dispatchEvent(new window.Event("input", { bubbles: true }));
  respond({ ok: true, text: async () => markup });
  await settle();
  assert.equal(document.querySelector("textarea"), draft);
  assert.equal(draft.value, "Digitado durante a requisição");
});

test("acompanha formulários inseridos por atualizações anteriores", async (t) => {
  const markup = `<section data-live-id="editor" data-live-resource="quotes">${composer}</section>`;
  const { window, document, refresh } = await browser(t, markup);
  const previous = document.querySelector("textarea");
  await refresh(markup, "quotes");
  const draft = document.querySelector("textarea");
  assert.notEqual(draft, previous);
  draft.value = "Novo rascunho";
  draft.dispatchEvent(new window.Event("change", { bubbles: true }));
  await refresh(markup, "quotes");
  assert.equal(document.querySelector("textarea"), draft);
  assert.equal(draft.value, "Novo rascunho");
});

test("preserva rolagem de leitura e acompanha mensagens apenas quando estava no fim", async (t) => {
  const { document, refresh } = await browser(t, threads("Antiga") + history("Antiga"));
  const list = document.querySelector(".thread-list");
  list.scrollTop = 45;
  list.scrollLeft = 12;
  document.querySelector(".message-stream").scrollTop = 300;
  await refresh(threads("Nova") + history("Nova"));
  assert.equal(document.querySelector(".thread-list").scrollTop, 45);
  assert.equal(document.querySelector(".thread-list").scrollLeft, 12);
  assert.equal(document.querySelector(".message-stream").scrollTop, 300);

  document.querySelector(".message-stream").scrollTop = 1000;
  await refresh(history("Mais recente").replace('data-test-height="1200"', 'data-test-height="1500"'));
  // No navegador a atribuição é limitada ao fim real pelo próprio layout.
  assert.equal(document.querySelector(".message-stream").scrollTop, 1500);
});

test("mantém regiões antigas sem ID quando o recurso é único", async (t) => {
  const markup = '<section data-live-resource="quotes proposals"><p>Antiga</p></section>';
  const { document, refresh } = await browser(t, markup);
  await refresh(markup.replace("Antiga", "Nova"), "proposals");
  assert.equal(document.querySelector("section p").textContent, "Nova");
});

test("ignora substituições ausentes ou ambíguas em vez de duplicar componentes", async (t) => {
  const legacy = '<section data-live-resource="quotes"><p>Antiga</p></section>';
  const { document, refresh } = await browser(t, history("Antiga") + legacy + legacy);
  const stream = document.querySelector(".message-stream");
  await refresh(threads("Nova"));
  assert.equal(document.querySelector(".message-stream"), stream);
  await refresh(history("Nova") + history("Duplicada"));
  assert.equal(document.querySelector(".message-stream"), stream);
  await refresh(legacy.replace("Antiga", "Nova"), "quotes");
  assert.deepEqual([...document.querySelectorAll("section p")].map((p) => p.textContent),
    ["Antiga", "Antiga"]);
});

test("preserva os componentes quando a atualização falha", async (t) => {
  const { window, document, emit } = await browser(t, threads("Antiga") + history("Antiga"));
  const stream = document.querySelector(".message-stream");
  window.fetch = async () => ({ ok: false });
  emit("messages");
  await settle();
  assert.equal(document.querySelector(".message-stream"), stream);
  window.fetch = async () => { throw new Error("Offline"); };
  emit("messages");
  await settle();
  assert.equal(document.querySelector(".message-stream"), stream);
});

test("distingue formulário expirado de permissão negada e preserva o preenchimento", async (t) => {
  const { window, document } = await browser(t, `
    <form method="post" action="/fornecedor/proposta/" data-async-form>
      <div data-form-status hidden></div>
      <input name="amount" value="950,00">
      <button type="submit">Enviar</button>
    </form>`);
  const form = document.querySelector("form");
  const status = form.querySelector("[data-form-status]");
  const submitWith = async (payload) => {
    window.fetch = async () => ({ ok: false, status: 403, json: async () => payload });
    form.requestSubmit();
    await settle();
    await settle();
  };

  await submitWith({ ok: false, error: { code: "csrf_failed", message: "técnico" } });
  assert.match(status.textContent, /sessão expirou/);
  assert.match(status.textContent, /recarregue a página ou entre novamente/);
  assert.doesNotMatch(status.textContent, /técnico|permissão/);
  assert.equal(form.elements.amount.value, "950,00");
  assert.equal(form.querySelector("button").disabled, false);

  await submitWith({ ok: false, error: { code: "permission_denied" } });
  assert.equal(status.textContent, "Sua conta não tem permissão para concluir esta ação.");
  assert.equal(form.elements.amount.value, "950,00");
});
