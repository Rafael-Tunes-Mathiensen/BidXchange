const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { test } = require("node:test");
const { JSDOM } = require("jsdom");

const source = fs.readFileSync(path.join(__dirname, "../../static/bidxchange/js/quote-wizard.js"), "utf8");
const interactions = fs.readFileSync(path.join(__dirname, "../../../static/ui/js/interactions.js"), "utf8");
const storageKey = "bidxchange:quote-wizard:v1:user-1:org-1";
const draftId = "31e90987-b0b6-4f80-8d56-ae0bd0b0b377";
const field = (name, control, error = "") => `<div class="field-group" ${name === "unit_custom" ? "data-unit-custom" : ""}>
  <label for="id_${name}">${name}</label>${control}
  <p id="help_${name}">Ajuda para ${name}</p>
  <div class="field-feedback">${error ? `<p class="field-error">${error}</p>` : ""}</div></div>`;
const input = (name, type = "text", attrs = "") => field(name,
  `<input id="id_${name}" name="${name}" type="${type}" aria-describedby="help_${name}" ${attrs}>`);
const select = (name, options, attrs = "") => field(name,
  `<select id="id_${name}" name="${name}" aria-describedby="help_${name}" ${attrs}>${options}</select>`);

function markup({ bound = false, error = false, timeZone = "America/Sao_Paulo" } = {}) {
  const stepFields = [
    input("title", "text", "required maxlength=180") + select("category", '<option value="">Escolha</option><option value="cat-1">Tecnologia</option>', "required")
      + field("description", '<textarea id="id_description" name="description" required aria-describedby="help_description"></textarea>')
      + input("quantity", "number", "required min=0.001 step=0.001")
      + select("unit", '<option value="unidades">Unidades</option><option value="OTHER">Outra</option>', "required")
      + input("unit_custom", "text", "maxlength=30"),
    select("urgency", '<option value="NORMAL">Normal</option><option value="HIGH">Alta</option>', "required")
      + field("closes_at", '<input id="id_closes_at" name="closes_at" type="datetime-local" required aria-describedby="help_closes_at">', error ? "Prazo recusado pelo servidor." : "")
      + input("delivery_deadline", "date", "required"),
    '<div data-wizard-review hidden><span data-review-field="title"></span><span data-review-field="description"></span><span data-review-field="unit"></span><span data-review-field="quantity"></span><span data-review-field="closes_at"></span><button type="button" data-wizard-edit="0">Alterar quantidade</button></div>',
  ];
  return `<!doctype html><body><form method="post" data-quote-wizard data-storage-key="${storageKey}" data-bound="${bound}" data-time-zone="${timeZone}">
    <input type="hidden" name="wizard_draft_id" value="${draftId}">
    <input type="hidden" name="csrfmiddlewaretoken" value="never-save-this">
    <ol data-wizard-progress hidden>${stepFields.map((_, index) => `<li><button type="button" data-wizard-goto="${index}">${index + 1}</button></li>`).join("")}</ol>
    <p data-wizard-status aria-live="polite"></p><p data-wizard-save-status aria-live="polite">Progresso nesta aba</p>
    ${stepFields.map((content, index) => `<fieldset data-wizard-step data-step-title="Etapa ${index + 1}"><h2 tabindex="-1">Etapa ${index + 1}</h2>${content}</fieldset>`).join("")}
    <div data-wizard-controls hidden><button type="button" data-wizard-back>Voltar</button><button type="button" data-wizard-next>Próxima etapa</button><button type="button" data-wizard-discard hidden>Descartar</button></div>
    <div data-wizard-actions><button type="submit" name="action" value="draft">Salvar rascunho</button><button type="submit" name="action" value="publish">Publicar cotação</button></div>
    <p data-wizard-publish-note>O rascunho é privado.</p>
  </form></body>`;
}

const localDate = (date, timeZone = "America/Sao_Paulo") => {
  return date.toLocaleString("sv-SE", { timeZone, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }).replace(" ", "T");
};
const values = () => ({
  title: "Projetores para as salas", category: "cat-1", description: "Três projetores com conexão HDMI.",
  quantity: "3", unit: "unidades", unit_custom: "", urgency: "NORMAL",
  closes_at: localDate(new Date(Date.now() + 86400000)),
  delivery_deadline: localDate(new Date(Date.now() + 3 * 86400000)).slice(0, 10),
});
const saved = (overrides = {}) => ({ version: 2, draftId, updatedAt: Date.now(), step: 2, values: values(), ...overrides });

async function wizard(options = {}) {
  const dom = new JSDOM(options.html || markup(options), {
    url: options.url || "https://bidxchange.example/instituicao/cotacoes/nova/", runScripts: "outside-only", pretendToBeVisual: true,
  });
  const { window } = dom;
  const { document } = window;
  await new Promise((resolve) => window.addEventListener("DOMContentLoaded", resolve));
  window.matchMedia = () => ({ matches: true, addEventListener() {}, addListener() {} });
  window.confirm = () => true;
  if (options.navigationType) window.performance.getEntriesByType = () => [{ type: options.navigationType }];
  Object.entries(options.storage || {}).forEach(([key, value]) => window.sessionStorage.setItem(key, typeof value === "string" ? value : JSON.stringify(value)));
  if (options.storageDenied) Object.defineProperty(window, "sessionStorage", { get() { throw new Error("Storage disabled"); } });
  const form = document.querySelector("form[data-quote-wizard]");
  Object.entries(options.initial || {}).forEach(([name, value]) => { form.elements.namedItem(name).value = value; });
  if (options.withInteractions) window.eval(interactions);
  window.eval(source);
  if (options.withInteractions) document.dispatchEvent(new window.Event("DOMContentLoaded"));
  return {
    dom, window, document, form,
    steps: [...document.querySelectorAll("[data-wizard-step]")],
    set(name, value) {
      const control = form.elements.namedItem(name);
      control.value = value;
      control.dispatchEvent(new window.Event("input", { bubbles: true }));
    },
    click(selector) { document.querySelector(selector).click(); },
    submit(action = "publish") {
      const event = new window.SubmitEvent("submit", { bubbles: true, cancelable: true, submitter: form.querySelector(`[value="${action}"]`) });
      form.dispatchEvent(event);
      return event;
    },
  };
}

test("melhoria progressiva mostra uma etapa e mantém envio convencional sem estrutura completa", async () => {
  const app = await wizard();
  const fallback = await wizard({ html: '<form data-quote-wizard><input name="title"><button type="submit">Enviar</button></form>' });
  try {
    assert.deepEqual(app.steps.map((step) => step.hidden), [false, true, true]);
    assert.equal(app.form.noValidate, true);
    assert.equal(app.document.querySelector("[data-wizard-actions]").hidden, true);
    assert.equal(app.document.querySelector("[data-wizard-publish-note]").hidden, true);
    assert.equal(app.document.querySelector("[data-wizard-progress]").hidden, false);
    assert.equal(app.document.querySelector("[data-wizard-discard]").hidden, false);
    assert.equal(fallback.form.noValidate, false);
  } finally { app.dom.window.close(); fallback.dom.window.close(); }
});

test("avanço valida campos, mantém ajuda acessível e permite voltar sem perder valores", async () => {
  const app = await wizard();
  try {
    app.click("[data-wizard-next]");
    const title = app.form.elements.title;
    assert.equal(app.steps[0].hidden, false);
    assert.equal(app.document.activeElement, title);
    assert.equal(title.getAttribute("aria-invalid"), "true");
    assert.match(title.getAttribute("aria-describedby"), /help_title.*id_title-wizard-error/);
    app.set("title", "Projetores");
    app.set("category", "cat-1");
    app.set("description", "Projetores com conexão HDMI.");
    app.set("quantity", "3");
    assert.equal(title.getAttribute("aria-describedby"), "help_title");
    app.click("[data-wizard-next]");
    assert.equal(app.steps[1].hidden, false);
    assert.equal(app.document.activeElement.tagName, "H2");
    assert.equal(app.document.querySelector('[data-wizard-goto="1"]').getAttribute("aria-current"), "step");
    app.set("description", "Descrição mantida");
    app.click("[data-wizard-back]");
    assert.equal(title.value, "Projetores");
    assert.equal(app.form.elements.description.value, "Descrição mantida");
    assert.equal(app.form.dataset.direction, "back");
  } finally { app.dom.window.close(); }
});

test("indicadores não pulam campos obrigatórios e Enter avança sem publicar", async () => {
  const app = await wizard({ withInteractions: true });
  try {
    app.click('[data-wizard-goto="2"]');
    assert.equal(app.steps[0].hidden, false);
    app.set("title", "Projetores");
    app.set("category", "cat-1");
    app.set("description", "Projetores com conexão HDMI.");
    app.set("quantity", "3");
    const enter = new app.window.KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true });
    app.form.elements.title.dispatchEvent(enter);
    assert.equal(enter.defaultPrevented, true);
    assert.equal(app.steps[1].hidden, false);
    const textareaEnter = new app.window.KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true });
    app.form.elements.description.dispatchEvent(textareaEnter);
    assert.equal(textareaEnter.defaultPrevented, false);
    assert.equal(app.submit().defaultPrevented, true);
    assert.equal(app.form.dataset.submitting, undefined);
  } finally { app.dom.window.close(); }
});

test("salva apenas os nove campos e recupera a etapa em recarga, isolando usuário e organização", async () => {
  const app = await wizard();
  let restored;
  try {
    app.set("title", "Compra em andamento");
    app.set("category", "cat-1");
    app.set("description", "Projetores com conexão HDMI.");
    app.set("quantity", "3");
    app.click("[data-wizard-next]");
    const record = JSON.parse(app.window.sessionStorage.getItem(storageKey));
    assert.equal(record.step, 1);
    assert.equal(Object.keys(record.values).length, 9);
    assert.equal(record.values.csrfmiddlewaretoken, undefined);
    assert.equal(record.values.wizard_draft_id, undefined);
    assert.equal(record.draftId, app.form.elements.wizard_draft_id.value);
    const otherKey = "bidxchange:quote-wizard:v1:user-1:org-2";
    restored = await wizard({ storage: { [storageKey]: record, [otherKey]: saved({ values: { ...values(), title: "Outra organização" } }) } });
    assert.equal(restored.form.elements.title.value, "Compra em andamento");
    assert.equal(restored.steps[1].hidden, false);
    assert.ok(restored.window.sessionStorage.getItem(otherKey));
    assert.match(restored.document.querySelector("[data-wizard-save-status]").textContent, /recuperado/);
  } finally { app.dom.window.close(); restored?.dom.window.close(); }
});

test("estado de outra organização não é restaurado", async () => {
  const app = await wizard({ storage: { "bidxchange:quote-wizard:v1:user-2:org-1": saved() } });
  try { assert.equal(app.form.elements.title.value, ""); } finally { app.dom.window.close(); }
});

test("POST inválido preserva dados do servidor e abre o primeiro erro com foco", async () => {
  const app = await wizard({ bound: true, error: true, initial: { ...values(), title: "Dados do POST" }, storage: { [storageKey]: saved() } });
  try {
    assert.equal(app.form.elements.title.value, "Dados do POST");
    assert.equal(app.steps[1].hidden, false);
    assert.equal(app.document.activeElement, app.form.elements.closes_at);
    assert.equal(JSON.parse(app.window.sessionStorage.getItem(storageKey)).values.title, "Dados do POST");
    assert.equal(JSON.parse(app.window.sessionStorage.getItem(storageKey)).step, 1);
    assert.ok(app.form.querySelector("#quote-server-error-0"));
    app.set("closes_at", values().closes_at);
    assert.equal(app.form.elements.closes_at.getAttribute("aria-describedby"), "help_closes_at");
    assert.equal(app.form.querySelector("#quote-server-error-0"), null);
  } finally { app.dom.window.close(); }
});

test("dados expirados, corrompidos e com esquema inválido não quebram o assistente", async () => {
  for (const record of ["{broken", saved({ updatedAt: Date.now() - 86400001 }), saved({ version: 3 }), saved({ step: 40 }), saved({ values: { title: "incompleto" } })]) {
    const app = await wizard({ storage: { [storageKey]: record } });
    try {
      assert.equal(app.steps[0].hidden, false);
      assert.equal(app.form.elements.title.value, "");
      assert.equal(app.window.sessionStorage.getItem(storageKey), null);
      assert.match(app.document.querySelector("[data-wizard-save-status]").textContent, /expirou ou não pôde/);
    } finally { app.dom.window.close(); }
  }
});

test("recupera as cinco etapas antigas nas três novas sem perder campos ou identidade", async () => {
  for (const [previous, current] of [0, 0, 0, 1, 2].entries()) {
    const app = await wizard({ storage: { [storageKey]: saved({ version: 1, step: previous }) } });
    try {
      assert.equal(app.steps[current].hidden, false);
      assert.equal(app.form.elements.wizard_draft_id.value, draftId);
      for (const [name, value] of Object.entries(values())) assert.equal(app.form.elements[name].value, value);
      app.window.dispatchEvent(new app.window.Event("pagehide"));
      const record = JSON.parse(app.window.sessionStorage.getItem(storageKey));
      assert.equal(record.version, 2);
      assert.equal(record.step, current);
    } finally { app.dom.window.close(); }
  }
});

test("pedido exige descrição e quantidade antes dos prazos e da revisão", async () => {
  const app = await wizard({ initial: { ...values(), description: "", quantity: "" } });
  try {
    app.click('[data-wizard-goto="2"]');
    assert.equal(app.steps[0].hidden, false);
    assert.equal(app.document.activeElement, app.form.elements.description);
    app.set("description", "Requisitos do pedido");
    app.click("[data-wizard-next]");
    assert.equal(app.document.activeElement, app.form.elements.quantity);
    app.set("quantity", "2.5");
    app.click("[data-wizard-next]");
    assert.equal(app.steps[1].hidden, false);
    app.click("[data-wizard-next]");
    assert.equal(app.steps[2].hidden, false);
    app.click('[data-wizard-edit="0"]');
    assert.equal(app.steps[0].hidden, false);
    assert.equal(app.form.elements.description.value, "Requisitos do pedido");
  } finally { app.dom.window.close(); }
});

test("armazenamento indisponível informa o limite e ainda permite navegar e enviar", async () => {
  const app = await wizard({ storageDenied: true, initial: values() });
  try {
    app.set("title", "Compra sem armazenamento");
    app.click('[data-wizard-goto="2"]');
    assert.equal(app.steps[2].hidden, false);
    assert.match(app.document.querySelector("[data-wizard-save-status]").textContent, /indisponível/);
    assert.equal(app.submit().defaultPrevented, false);
  } finally { app.dom.window.close(); }
});

test("unidade personalizada é obrigatória somente para Outra e aparece como texto na revisão", async () => {
  const app = await wizard({ initial: values() });
  try {
    app.set("unit", "OTHER");
    app.click('[data-wizard-goto="2"]');
    assert.equal(app.steps[0].hidden, false);
    assert.equal(app.form.elements.unit_custom.required, true);
    assert.equal(app.document.activeElement, app.form.elements.unit_custom);
    app.set("unit_custom", "resmas");
    app.set("title", "<img src=x onerror=alert(1)>");
    app.click('[data-wizard-goto="2"]');
    assert.equal(app.document.querySelector('[data-review-field="unit"]').textContent, "resmas");
    assert.equal(app.document.querySelector('[data-review-field="title"] img'), null);
    assert.match(app.document.querySelector('[data-review-field="title"]').textContent, /<img/);
    app.click('[data-wizard-edit="0"]');
    app.set("unit", "unidades");
    assert.equal(app.form.elements.unit_custom.required, false);
    assert.equal(app.document.querySelector("[data-unit-custom]").hidden, true);
    assert.equal(app.form.elements.unit_custom.value, "resmas");
  } finally { app.dom.window.close(); }
});

test("prazo mínimo e entrega anterior impedem avanço e envio, sem prazo máximo", async () => {
  const app = await wizard({ initial: values() });
  try {
    app.set("closes_at", localDate(new Date(Date.now() + 120000)));
    app.click('[data-wizard-goto="2"]');
    assert.equal(app.steps[1].hidden, false);
    assert.match(app.form.elements.closes_at.validationMessage, /1 hora/);
    app.set("closes_at", localDate(new Date(Date.now() + 31 * 86400000)));
    app.set("delivery_deadline", localDate(new Date(Date.now() + 32 * 86400000)).slice(0, 10));
    app.click("[data-wizard-next]");
    assert.equal(app.steps[2].hidden, false);
    assert.equal(app.form.elements.closes_at.max, "");
    assert.equal(app.form.elements.closes_at.validationMessage, "");
    assert.equal(app.submit().defaultPrevented, false);
    app.click("[data-wizard-back]");
    app.set("closes_at", values().closes_at);
    app.set("delivery_deadline", localDate(new Date()).slice(0, 10));
    app.click("[data-wizard-next]");
    assert.equal(app.document.activeElement, app.form.elements.delivery_deadline);
    assert.match(app.form.elements.delivery_deadline.validationMessage, /antes do encerramento/);
    app.set("delivery_deadline", values().delivery_deadline);
    app.click("[data-wizard-next]");
    assert.equal(app.steps[2].hidden, false);
    app.set("closes_at", localDate(new Date(Date.now() + 120000)));
    assert.equal(app.submit().defaultPrevented, true);
    assert.equal(app.steps[1].hidden, false);
  } finally { app.dom.window.close(); }
});

test("rascunho e publicação enviam somente na revisão e mantêm progresso até confirmação do servidor", async () => {
  for (const action of ["draft", "publish"]) {
    const app = await wizard({ initial: values(), withInteractions: true });
    try {
      app.set("title", "Pedido conferido");
      app.click('[data-wizard-goto="2"]');
      assert.equal(app.document.querySelector("[data-wizard-actions]").hidden, false);
      assert.equal(app.document.querySelector("[data-wizard-publish-note]").hidden, false);
      const submitted = app.submit(action);
      assert.equal(submitted.defaultPrevented, false);
      assert.equal(submitted.submitter.value, action);
      assert.equal(submitted.submitter.disabled, false);
      assert.equal(new app.window.FormData(app.form, submitted.submitter).get("action"), action);
      assert.equal(submitted.submitter.getAttribute("aria-busy"), "true");
      const spinner = submitted.submitter.querySelector(".spinner-border[data-submit-spinner]");
      assert.ok(spinner);
      assert.equal(spinner.getAttribute("aria-hidden"), "true");
      assert.equal(app.form.dataset.submitting, "true");
      assert.ok(app.window.sessionStorage.getItem(storageKey));
    } finally { app.dom.window.close(); }
  }
  const completed = await wizard({ html: `<div data-quote-wizard-completed data-storage-key="${storageKey}" data-draft-id="${draftId}"></div>`, storage: { [storageKey]: saved(), "unrelated-key": "keep" } });
  try {
    assert.equal(completed.window.sessionStorage.getItem(storageKey), null);
    assert.equal(completed.window.sessionStorage.getItem("unrelated-key"), "keep");
  } finally { completed.dom.window.close(); }
});

test("confirmação antiga não apaga progresso mais recente e cada edição renova sua identificação", async () => {
  const app = await wizard({ initial: values() });
  let completed;
  try {
    app.set("title", "Primeira versão");
    const firstId = app.form.elements.wizard_draft_id.value;
    app.set("title", "Versão mais recente");
    const secondId = app.form.elements.wizard_draft_id.value;
    assert.notEqual(firstId, secondId);
    const progress = JSON.parse(app.window.sessionStorage.getItem(storageKey));
    completed = await wizard({
      html: `<div data-quote-wizard-completed data-storage-key="${storageKey}" data-draft-id="${firstId}"></div>`,
      storage: { [storageKey]: progress },
    });
    assert.equal(JSON.parse(completed.window.sessionStorage.getItem(storageKey)).values.title, "Versão mais recente");
  } finally { app.dom.window.close(); completed?.dom.window.close(); }
});

test("confirmação processada remove apenas seu token da URL preservando filtros e fragmento", async () => {
  const app = await wizard({
    html: `<div data-quote-wizard-completed data-storage-key="${storageKey}" data-draft-id="${draftId}"></div>`,
    storage: { [storageKey]: saved() },
    url: "https://bidxchange.example/instituicao/cotacoes/123/?filter=active&wizard_completed=signed-result&order=title#details",
  });
  try {
    assert.equal(app.window.location.href, "https://bidxchange.example/instituicao/cotacoes/123/?filter=active&order=title#details");
    assert.equal(app.window.history.length, 1);
    assert.equal(app.window.sessionStorage.getItem(storageKey), null);
  } finally { app.dom.window.close(); }
});

test("voltar pelo cache após sucesso não ressuscita nem reenvia a cotação concluída", async () => {
  const app = await wizard({ initial: values(), withInteractions: true });
  try {
    app.set("title", "Cotação concluída");
    app.click('[data-wizard-goto="2"]');
    const previousId = app.form.elements.wizard_draft_id.value;
    assert.equal(app.submit().defaultPrevented, false);
    app.window.dispatchEvent(new app.window.Event("pagehide"));
    app.window.sessionStorage.removeItem(storageKey);
    app.window.dispatchEvent(new app.window.PageTransitionEvent("pageshow", { persisted: true }));
    assert.equal(app.form.elements.title.value, "");
    assert.notEqual(app.form.elements.wizard_draft_id.value, previousId);
    assert.equal(app.steps[0].hidden, false);
    assert.equal(app.form.dataset.submitting, undefined);
    assert.equal(app.form.querySelector("[data-submit-spinner]"), null);
    assert.equal(app.form.querySelector('[aria-busy="true"]'), null);
    app.window.dispatchEvent(new app.window.Event("pagehide"));
    assert.equal(app.window.sessionStorage.getItem(storageKey), null);
    assert.equal(app.submit().defaultPrevented, true);
  } finally { app.dom.window.close(); }
});

test("voltar a um envio antigo recupera o progresso novo sem sobrescrevê-lo", async () => {
  const app = await wizard({ initial: values() });
  try {
    app.click('[data-wizard-goto="2"]');
    assert.equal(app.submit().defaultPrevented, false);
    const latest = saved({ draftId: "5d93cce9-ab6f-4b21-927a-6b27f1877f97", step: 1, values: { ...values(), title: "Nova compra" } });
    app.window.sessionStorage.setItem(storageKey, JSON.stringify(latest));
    app.window.dispatchEvent(new app.window.PageTransitionEvent("pageshow", { persisted: true }));
    assert.equal(app.form.elements.title.value, "Nova compra");
    assert.equal(app.form.elements.wizard_draft_id.value, latest.draftId);
    assert.equal(app.steps[1].hidden, false);
    app.window.dispatchEvent(new app.window.Event("pagehide"));
    assert.equal(JSON.parse(app.window.sessionStorage.getItem(storageKey)).draftId, latest.draftId);
  } finally { app.dom.window.close(); }
});

test("histórico sem BFCache limpa campos concluídos restaurados pelo navegador após pageshow", async () => {
  const app = await wizard({ navigationType: "back_forward" });
  try {
    app.window.dispatchEvent(new app.window.PageTransitionEvent("pageshow", { persisted: false }));
    Object.entries(values()).forEach(([name, value]) => { app.form.elements.namedItem(name).value = value; });
    app.form.elements.wizard_draft_id.value = draftId;
    await new Promise((resolve) => app.window.setTimeout(resolve, 0));
    assert.equal(app.form.elements.title.value, "");
    assert.equal(app.form.elements.description.value, "");
    assert.equal(app.steps[0].hidden, false);
    assert.notEqual(app.form.elements.wizard_draft_id.value, draftId);
    app.window.dispatchEvent(new app.window.Event("pagehide"));
    assert.equal(app.window.sessionStorage.getItem(storageKey), null);
  } finally { app.dom.window.close(); }
});

test("histórico sem BFCache prioriza progresso válido sobre valores nativos antigos", async () => {
  const latest = saved({ values: { ...values(), title: "Compra mais recente" }, step: 2 });
  const app = await wizard({ navigationType: "back_forward", storage: { [storageKey]: latest } });
  try {
    app.window.dispatchEvent(new app.window.PageTransitionEvent("pageshow", { persisted: false }));
    app.form.elements.title.value = "Cotação já enviada";
    await new Promise((resolve) => app.window.setTimeout(resolve, 0));
    assert.equal(app.form.elements.title.value, "Compra mais recente");
    assert.equal(app.steps[2].hidden, false);
    app.window.dispatchEvent(new app.window.Event("pagehide"));
    assert.equal(JSON.parse(app.window.sessionStorage.getItem(storageKey)).values.title, "Compra mais recente");
  } finally { app.dom.window.close(); }
});

test("retorno a POST inválido da tentativa atual preserva valores e mensagens do servidor", async () => {
  const app = await wizard({
    navigationType: "back_forward", bound: true, error: true,
    initial: { ...values(), title: "POST recusado" },
    storage: { [storageKey]: saved({ values: { ...values(), title: "POST recusado" } }) },
  });
  try {
    app.window.dispatchEvent(new app.window.PageTransitionEvent("pageshow", { persisted: false }));
    await new Promise((resolve) => app.window.setTimeout(resolve, 0));
    assert.equal(app.form.elements.title.value, "POST recusado");
    assert.ok(app.form.querySelector("#quote-server-error-0"));
    assert.equal(app.steps[1].hidden, false);
  } finally { app.dom.window.close(); }
});

test("retorno histórico a POST antigo preserva a tentativa mais recente antes de qualquer salvamento", async () => {
  const latest = saved({
    draftId: "5d93cce9-ab6f-4b21-927a-6b27f1877f97", step: 1,
    values: { ...values(), title: "Nova necessidade em andamento" },
  });
  const app = await wizard({
    navigationType: "back_forward", bound: true, error: true,
    initial: { ...values(), title: "POST antigo recusado" }, storage: { [storageKey]: latest },
  });
  try {
    assert.equal(JSON.parse(app.window.sessionStorage.getItem(storageKey)).draftId, latest.draftId);
    assert.equal(app.form.elements.title.value, latest.values.title);
    assert.equal(app.form.dataset.bound, "false");
    assert.equal(app.form.querySelector("#quote-server-error-0"), null);
    app.window.dispatchEvent(new app.window.PageTransitionEvent("pageshow", { persisted: false }));
    app.form.elements.title.value = "POST antigo restaurado pelo navegador";
    app.form.elements.wizard_draft_id.value = draftId;
    await new Promise((resolve) => app.window.setTimeout(resolve, 0));
    app.window.dispatchEvent(new app.window.Event("pagehide"));
    const persisted = JSON.parse(app.window.sessionStorage.getItem(storageKey));
    assert.equal(persisted.values.title, latest.values.title);
    assert.equal(persisted.draftId, latest.draftId);
    assert.equal(app.steps[1].hidden, false);
  } finally { app.dom.window.close(); }
});

test("BFCache de POST inválido também recupera nova tentativa iniciada depois", async () => {
  const app = await wizard({ bound: true, error: true, initial: { ...values(), title: "POST antigo" } });
  try {
    const latest = saved({
      draftId: "5d93cce9-ab6f-4b21-927a-6b27f1877f97", step: 2,
      values: { ...values(), title: "Pedido mais recente" },
    });
    app.window.sessionStorage.setItem(storageKey, JSON.stringify(latest));
    app.window.dispatchEvent(new app.window.PageTransitionEvent("pageshow", { persisted: true }));
    await new Promise((resolve) => app.window.setTimeout(resolve, 0));
    app.window.dispatchEvent(new app.window.Event("pagehide"));
    assert.equal(app.form.elements.title.value, latest.values.title);
    assert.equal(app.form.querySelector("#quote-server-error-0"), null);
    assert.equal(JSON.parse(app.window.sessionStorage.getItem(storageKey)).draftId, latest.draftId);
    assert.equal(app.steps[2].hidden, false);
  } finally { app.dom.window.close(); }
});

test("validação de prazo segue o fuso do servidor, independente do navegador", async () => {
  for (const timeZone of ["America/Sao_Paulo", "Asia/Tokyo", "America/Los_Angeles"]) {
    const app = await wizard({ timeZone, initial: {
      ...values(), closes_at: localDate(new Date(Date.now() + 61 * 60000), timeZone),
      delivery_deadline: localDate(new Date(Date.now() + 86400000), timeZone).slice(0, 10),
    } });
    try {
      app.click('[data-wizard-goto="2"]');
      assert.equal(app.steps[2].hidden, false, timeZone);
      app.set("closes_at", localDate(new Date(Date.now() + 2 * 60000), timeZone));
      assert.equal(app.submit().defaultPrevented, true, timeZone);
      assert.match(app.form.elements.closes_at.validationMessage, /1 hora/);
    } finally { app.dom.window.close(); }
  }
});

test("recusa 59 minutos, aceita uma hora exata e não corrige o horário escolhido", async () => {
  const app = await wizard({ initial: values() });
  try {
    const now = Math.floor(Date.now() / 60000) * 60000;
    app.window.Date.now = () => now;
    const tooSoon = localDate(new Date(now + 59 * 60000));
    app.set("closes_at", tooSoon);
    app.click('[data-wizard-goto="2"]');
    assert.equal(app.steps[1].hidden, false);
    assert.match(app.form.elements.closes_at.validationMessage, /1 hora/);
    assert.equal(app.form.elements.closes_at.value, tooSoon);
    const minimum = localDate(new Date(now + 60 * 60000));
    app.set("closes_at", minimum);
    app.click("[data-wizard-next]");
    assert.equal(app.steps[2].hidden, false);
    assert.equal(app.form.elements.closes_at.min, minimum);
    assert.equal(app.submit().defaultPrevented, false);
  } finally { app.dom.window.close(); }
});

test("cancelar descarte mantém tudo; confirmar limpa dados e não recria progresso ao sair", async () => {
  const app = await wizard({ storage: { [storageKey]: saved() } });
  try {
    app.window.confirm = () => false;
    app.click("[data-wizard-discard]");
    assert.equal(app.form.elements.title.value, values().title);
    assert.ok(app.window.sessionStorage.getItem(storageKey));
    app.window.confirm = () => true;
    app.click("[data-wizard-discard]");
    assert.equal(app.form.elements.title.value, "");
    assert.equal(app.steps[0].hidden, false);
    app.window.dispatchEvent(new app.window.Event("pagehide"));
    assert.equal(app.window.sessionStorage.getItem(storageKey), null);
  } finally { app.dom.window.close(); }
});
