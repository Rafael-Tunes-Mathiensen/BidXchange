const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { test } = require("node:test");
const { JSDOM } = require("jsdom");

const root = path.resolve(__dirname, "../../..");
const source = fs.readFileSync(path.join(root, "bidxchange/static/bidxchange/js/proposal-wizard.js"), "utf8");
const realtime = fs.readFileSync(path.join(root, "bidxchange/static/bidxchange/js/realtime.js"), "utf8");
const interactions = fs.readFileSync(path.join(root, "static/ui/js/interactions.js"), "utf8");
const field = (name, control) => `<div class="field-group">${control}<div id="id_${name}_error" data-field-errors="${name}"></div></div>`;
const markup = () => `<body><form method="post" action="/enviar/" data-proposal-wizard data-async-form>
  <ol data-proposal-progress hidden>${[0, 1, 2].map(i => `<li><button type="button" data-proposal-goto="${i}">${i}<small data-proposal-step-error hidden>Revise</small></button></li>`).join("")}</ol>
  <div data-form-status hidden></div>
  <fieldset data-proposal-step><h3 tabindex="-1">Oferta</h3>
    ${field("amount", '<input name="amount" required>')}
    ${field("delivery_date", '<input name="delivery_date" type="date" required min="2026-10-11" max="2026-10-13">')}
  </fieldset>
  <fieldset data-proposal-step><h3 tabindex="-1">Condições</h3>
    ${field("payment_terms", '<textarea name="payment_terms" required maxlength="100"></textarea>')}
    ${field("brand", '<input name="brand">')}
    ${field("notes", '<textarea name="notes"></textarea>')}
    ${field("issues_tax_document", '<input name="issues_tax_document" type="checkbox">')}
  </fieldset>
  <fieldset data-proposal-step hidden><h3 tabindex="-1">Revisão</h3>
    ${["amount", "delivery_date", "payment_terms", "brand", "notes", "issues_tax_document"].map(name => `<span data-proposal-review="${name}"></span><button type="button" data-proposal-edit="${name}">Editar</button>`).join("")}
  </fieldset>
  <a href="/cotacoes/" data-proposal-exit>Sair</a><button type="button" data-proposal-back hidden>Voltar</button>
  <p data-proposal-status></p><button type="button" data-proposal-next hidden>Continuar</button>
  <button type="submit" data-proposal-submit>Enviar oferta</button>
  </form></body>`;

async function app(t, { initial = {}, serverError, integrated = false } = {}) {
  const dom = new JSDOM(markup(), { url: "https://example.test/cotacao/", runScripts: "outside-only", pretendToBeVisual: true });
  t.after(() => dom.window.close());
  const { window } = dom;
  const { document } = window;
  await new Promise(resolve => window.addEventListener("DOMContentLoaded", resolve));
  const form = document.querySelector("form");
  Object.entries(initial).forEach(([name, value]) => { form.elements.namedItem(name).value = value; });
  if (serverError) form.elements.namedItem(serverError).setAttribute("aria-invalid", "true");
  if (integrated) { window.eval(interactions); window.eval(realtime); }
  window.eval(source);
  if (integrated) document.dispatchEvent(new window.Event("DOMContentLoaded"));
  return {
    window, document, form,
    field: name => form.elements.namedItem(name),
    click: selector => form.querySelector(selector).click(),
    set(name, value) {
      const input = form.elements.namedItem(name);
      input.value = value;
      input.dispatchEvent(new window.Event("input", { bubbles: true }));
    },
    submit() {
      const event = new window.SubmitEvent("submit", { bubbles: true, cancelable: true, submitter: form.querySelector("[data-proposal-submit]") });
      form.dispatchEvent(event);
      return event;
    },
    visible() { return [...form.querySelectorAll("[data-proposal-step]")].findIndex(step => !step.hidden); },
  };
}
const fillOffer = a => { a.set("amount", "123456"); a.set("delivery_date", "2026-10-13"); };
const fillAll = a => { fillOffer(a); a.set("payment_terms", "30 dias"); };
const settle = () => new Promise(resolve => setImmediate(resolve));

test("formata durante a digitação, preserva centavos e permite editar no meio", async t => {
  const a = await app(t);
  a.set("amount", "1");
  assert.equal(a.field("amount").value, "R$ 0,01");
  a.set("amount", "123456");
  assert.equal(a.field("amount").value, "R$ 1.234,56");
  a.field("amount").value = "R$ 19.234,56";
  a.field("amount").setSelectionRange(5, 5);
  a.field("amount").dispatchEvent(new a.window.Event("input", { bubbles: true }));
  assert.equal(a.field("amount").value, "R$ 19.234,56");
  assert.equal(a.field("amount").selectionStart, 5);
  a.set("amount", "");
  assert.equal(a.field("amount").value, "");
});

test("voltar e editar preserva todos os campos; revisão usa texto seguro", async t => {
  const a = await app(t, { initial: { amount: "1234.56" } });
  assert.equal(a.field("amount").value, "R$ 1.234,56");
  fillAll(a);
  a.set("notes", "<img src=x onerror=alert(1)>");
  a.field("issues_tax_document").checked = true;
  a.click("[data-proposal-next]");
  a.click("[data-proposal-next]");
  assert.equal(a.visible(), 2);
  assert.equal(a.form.querySelector('[data-proposal-review="notes"]').textContent, "<img src=x onerror=alert(1)>");
  assert.equal(a.form.querySelectorAll("img").length, 0);
  assert.equal(a.form.querySelector('[data-proposal-review="issues_tax_document"]').textContent, "Sim");
  a.click('[data-proposal-edit="amount"]');
  assert.equal(a.visible(), 0);
  assert.equal(a.document.activeElement, a.field("amount"));
  a.set("amount", "987654");
  a.click('[data-proposal-goto="2"]');
  assert.equal(a.form.querySelector('[data-proposal-review="amount"]').textContent, "R$ 9.876,54");
  assert.equal(a.field("payment_terms").value, "30 dias");
  assert.equal(a.field("notes").value, "<img src=x onerror=alert(1)>");
  assert.equal(new a.window.FormData(a.form).get("amount"), "R$ 9.876,54");
});

test("bloqueia avanço e envio prematuro; destaca a etapa e foca erro", async t => {
  const a = await app(t, { integrated: true });
  let calls = 0;
  a.window.fetch = async () => { calls++; throw Error("Não deveria enviar"); };
  assert.equal(a.submit().defaultPrevented, true);
  assert.equal(a.visible(), 0);
  assert.equal(a.field("amount").getAttribute("aria-invalid"), "true");
  assert.equal(a.document.activeElement, a.field("amount"));
  fillOffer(a);
  a.submit();
  assert.equal(a.visible(), 1);
  a.click('[data-proposal-goto="2"]');
  assert.equal(a.visible(), 1);
  assert.equal(a.field("payment_terms").getAttribute("aria-invalid"), "true");
  assert.equal(a.form.querySelectorAll("[data-proposal-step-error]")[1].hidden, false);
  await settle();
  assert.equal(calls, 0);
  assert.equal(a.form.dataset.submitting, undefined);
});

test("rejeita zero, negativos, valor excessivo e entrega além do prazo", async t => {
  const a = await app(t);
  fillOffer(a);
  for (const invalid of ["0", "-1,00", "100000000000000"]) {
    a.set("amount", invalid);
    a.click("[data-proposal-next]");
    assert.equal(a.visible(), 0);
    assert.equal(a.field("amount").validity.valid, false);
  }
  a.set("amount", "123456");
  a.set("delivery_date", "2026-10-14");
  a.click("[data-proposal-next]");
  assert.equal(a.document.activeElement, a.field("delivery_date"));
});

test("abre etapa do erro retornado em HTML e mantém os dados iniciais", async t => {
  const a = await app(t, { serverError: "payment_terms", initial: { amount: "R$ 1.234,56", notes: "Preservar" } });
  assert.equal(a.visible(), 1);
  assert.equal(a.field("notes").value, "Preservar");
  assert.equal(a.field("amount").value, "R$ 1.234,56");
  const rejectedAmount = await app(t, { serverError: "amount", initial: { amount: "1,234" } });
  assert.equal(rejectedAmount.visible(), 0);
  assert.equal(rejectedAmount.field("amount").value, "1,234");
});

test("erro assíncrono revela campo oculto; falha de rede permite nova tentativa", async t => {
  const a = await app(t, { integrated: true });
  fillAll(a);
  a.click('[data-proposal-goto="2"]');
  a.window.fetch = async () => ({ status: 422, ok: false, json: async () => ({ errors: { payment_terms: [{ message: "Condição recusada" }] } }) });
  a.submit();
  await settle();
  assert.equal(a.visible(), 1);
  assert.equal(a.document.activeElement, a.field("payment_terms"));
  assert.match(a.form.querySelector('[data-field-errors="payment_terms"]').textContent, /Condição recusada/);
  a.set("payment_terms", "À vista");
  a.click("[data-proposal-next]");
  let calls = 0;
  a.window.fetch = async () => { calls++; throw Error("Offline"); };
  a.submit();
  await settle();
  assert.equal(a.visible(), 2);
  assert.equal(a.field("amount").value, "R$ 1.234,56");
  assert.equal(a.form.querySelector("[data-proposal-submit]").disabled, false);
  assert.equal(a.form.dataset.asyncSubmitting, undefined);
  assert.match(a.form.querySelector("[data-form-status]").textContent, /preservados/);
  a.submit();
  await settle();
  assert.equal(calls, 2);
});


test("avanço válido remove o aviso de validação cliente após corrigir campos", async t => {
  const a = await app(t, { integrated: true });
  const status = a.form.querySelector("[data-form-status]");
  a.click("[data-proposal-next]");
  assert.equal(status.hidden, false);
  assert.match(status.textContent, /Revise o campo indicado/);
  fillOffer(a);
  a.click("[data-proposal-next]");
  assert.equal(a.visible(), 1);
  assert.equal(status.hidden, true);
  a.click("[data-proposal-next]");
  assert.equal(status.hidden, false);
  a.set("payment_terms", "30 dias");
  a.click("[data-proposal-next]");
  assert.equal(a.visible(), 2);
  assert.equal(status.hidden, true);
  assert.equal(status.textContent, "");
});

test("validação e avanço preservam avisos do servidor, rede e CSRF", async t => {
  for (const scenario of ["html", "server", "network", "csrf"]) {
    await t.test(scenario, async t => {
      const a = await app(t, { integrated: true });
      const status = a.form.querySelector("[data-form-status]");
      fillAll(a);
      a.click('[data-proposal-goto="2"]');
      if (scenario === "html") {
        status.textContent = "A cotação foi encerrada. Os dados foram preservados.";
        status.hidden = false;
      } else {
        a.window.fetch = async () => {
          if (scenario === "network") throw Error("Offline");
          return scenario === "csrf"
            ? { status: 403, ok: false, json: async () => ({ error: { code: "csrf_failed" } }) }
            : { status: 422, ok: false, json: async () => ({ errors: { payment_terms: [{ message: "Condição recusada" }] } }) };
        };
        a.submit();
        await settle();
      }
      const message = status.textContent;
      assert.equal(status.hidden, false);
      assert.notEqual(message, "");
      a.click('[data-proposal-goto="0"]');
      a.set("amount", "0");
      a.click("[data-proposal-next]");
      assert.equal(a.visible(), 0);
      assert.equal(status.textContent, message);
      fillAll(a);
      a.click('[data-proposal-goto="2"]');
      assert.equal(a.visible(), 2);
      assert.equal(status.hidden, false);
      assert.equal(status.textContent, message);
    });
  }
});
