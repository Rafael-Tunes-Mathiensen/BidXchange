const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const { JSDOM } = require("jsdom");

const script = fs.readFileSync(path.join(__dirname, "../../../accounts/static/accounts/js/signup-draft.js"), "utf8");
const groups = [["full_name", "email"], ["legal_name", "trade_name", "cnpj", "phone"],
  ["postal_code", "street", "number", "complement", "district", "city", "state"],
  ["password1", "password2", "terms_accepted"]];
const values = {full_name: "Ana Martins", email: "ana@example.com", legal_name: "Escola",
  trade_name: "", cnpj: "04.252.011/0001-10", phone: "+5511999999999",
  postal_code: "01001-000", street: "Praça da Sé", number: "S/N", complement: "",
  district: "Sé", city: "São Paulo", state: "SP", password1: "Muito-Segura-2026!", password2: "Muito-Segura-2026!"};
function field(name) {
  const optional = ["trade_name", "complement"].includes(name);
  const attrs = `id="id_${name}" name="${name}" ${optional ? "" : "required"}`;
  const control = name === "state" ? `<select ${attrs}><option value="">Selecione</option><option value="SP">SP</option></select>` :
    `<input ${attrs} type="${name === "terms_accepted" ? "checkbox" : name === "email" ? "email" : "text"}"
       ${name === "postal_code" ? 'data-input-mask="cep" maxlength="9"' : ""} ${name === "cnpj" ? 'data-input-mask="cnpj"' : ""}>`;
  return `${control}<div id="id_${name}_error" data-field-feedback-container="id_${name}"></div>`;
}
function setup(fetch) {
  const dom = new JSDOM(`<div data-signup-alert hidden></div><form data-signup-form data-postal-code-url="/cep/">
    <nav data-signup-progress hidden>${groups.map((_, i) => `<button type="button" data-signup-goto="${i}">${i}</button>`).join("")}<p data-signup-step-status></p></nav>
    ${groups.map((names) => `<fieldset data-signup-step><legend>Etapa</legend>${names.map(field).join("")}</fieldset>`).join("")}
    <p data-postal-code-status></p><button type="submit">Criar</button>
    <div data-signup-controls hidden><button type="button" data-signup-back>Voltar</button><button type="button" data-signup-next>Continuar</button></div></form>`,
    {url: "https://bidxchange.example/cadastro/", runScripts: "outside-only", pretendToBeVisual: true});
  dom.window.fetch = fetch || (() => { throw new Error("Unexpected fetch"); });
  dom.window.HTMLElement.prototype.scrollIntoView = () => {};
  dom.window.eval(script);
  return dom;
}
function fill(dom, names = Object.keys(values)) {
  for (const name of names) dom.window.document.querySelector(`[name="${name}"]`).value = values[name];
}
function click(dom, selector) { dom.window.document.querySelector(selector).click(); }
const tick = () => new Promise((resolve) => setImmediate(resolve));

test("wizard blocks invalid step locally and allows returning without losing values", () => {
  const dom = setup();
  click(dom, "[data-signup-next]");
  assert.equal(dom.window.document.activeElement.name, "full_name");
  assert.equal(dom.window.document.querySelector('[name="full_name"]').getAttribute("aria-describedby"), "id_full_name_error");
  fill(dom, groups[0]);
  click(dom, "[data-signup-next]");
  assert.equal(dom.window.document.querySelectorAll("[data-signup-step]")[1].hidden, false);
  click(dom, "[data-signup-back]");
  assert.equal(dom.window.document.querySelector('[name="full_name"]').value, "Ana Martins");
  dom.window.close();
});

test("CEP mask, CNPJ mask and address fields are retained in safe draft without passwords", () => {
  const dom = setup(); const {window} = dom;
  fill(dom);
  const cep = window.document.querySelector('[name="postal_code"]');
  cep.value = "01001000"; cep.dispatchEvent(new window.Event("input"));
  assert.equal(cep.value, "01001-000");
  const cnpj = window.document.querySelector('[name="cnpj"]');
  cnpj.value = "04252011000110"; cnpj.dispatchEvent(new window.Event("input"));
  assert.equal(cnpj.value, "04.252.011/0001-10");
  const draft = JSON.parse(window.sessionStorage.getItem("bidxchange:signup-draft:v2"));
  assert.equal(draft.city, "São Paulo"); assert.equal(draft.state, "SP");
  assert.equal(draft.password1, undefined); assert.equal(draft.terms_accepted, undefined);
  window.close();
});

test("lookup preserves edits made while waiting and ignores stale CEP response", async () => {
  const pending = [];
  const dom = setup(() => new Promise((resolve) => pending.push(resolve)));
  const {window} = dom; const cep = window.document.querySelector('[name="postal_code"]');
  const street = window.document.querySelector('[name="street"]');
  cep.value = "01001-000"; cep.dispatchEvent(new window.Event("blur"));
  street.value = "Minha correção";
  pending[0]({ok: true, json: async () => ({street: "Praça da Sé", district: "Sé", city: "São Paulo", state: "SP"})});
  await tick(); await tick();
  assert.equal(street.value, "Minha correção");
  assert.equal(window.document.querySelector('[name="city"]').value, "São Paulo");
  cep.value = "20040-020"; cep.dispatchEvent(new window.Event("blur"));
  cep.value = "30130-010"; cep.dispatchEvent(new window.Event("input"));
  pending[1]({ok: true, json: async () => ({city: "Rio de Janeiro", state: "RJ"})});
  await tick(); await tick();
  assert.equal(window.document.querySelector('[name="city"]').value, "São Paulo");
  window.close();
});

test("lookup error leaves manual entry available, then backend error opens the correct step", async () => {
  let mode = "lookup";
  const dom = setup(async () => mode === "lookup" ? ({ok: false, json: async () => ({message: "CEP não encontrado. Preencha manualmente."})}) :
    ({ok: false, json: async () => ({errors: {postal_code: ["CEP inválido"]}})}));
  const {window} = dom; const cep = window.document.querySelector('[name="postal_code"]');
  cep.value = "01001-000"; cep.dispatchEvent(new window.Event("blur"));
  await tick(); await tick();
  assert.match(window.document.querySelector("[data-postal-code-status]").textContent, /manualmente/);
  assert.equal(window.document.querySelector('[name="street"]').disabled, false);
  fill(dom); window.document.querySelector('[name="terms_accepted"]').checked = true;
  click(dom, '[data-signup-goto="3"]');
  mode = "submit";
  window.document.querySelector("form").dispatchEvent(new window.Event("submit", {cancelable: true}));
  await tick(); await tick();
  assert.equal(window.document.querySelectorAll("[data-signup-step]")[2].hidden, false);
  assert.equal(window.document.activeElement.name, "postal_code");
  assert.equal(window.document.querySelector('[name="password1"]').value, values.password1);
  window.close();
});

test("invalid or incomplete CEP prevents sending registration even when submit is triggered directly", () => {
  const dom = setup(); fill(dom); dom.window.document.querySelector('[name="terms_accepted"]').checked = true;
  click(dom, '[data-signup-goto="3"]');
  dom.window.document.querySelector('[name="postal_code"]').value = "123";
  dom.window.document.querySelector("form").dispatchEvent(new dom.window.Event("submit", {cancelable:true}));
  assert.equal(dom.window.document.activeElement.name, "postal_code");
  assert.equal(dom.window.document.querySelectorAll("[data-signup-step]")[2].hidden, false);
  dom.window.close();
});
