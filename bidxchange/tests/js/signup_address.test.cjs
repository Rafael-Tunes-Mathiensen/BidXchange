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
    ${groups.map((names) => `<fieldset><legend>Seção</legend>${names.map(field).join("")}</fieldset>`).join("")}
    <p data-postal-code-status></p><button type="submit">Criar</button>
    </form>`,
    {url: "https://bidxchange.example/cadastro/", runScripts: "outside-only", pretendToBeVisual: true});
  dom.window.fetch = fetch || (() => { throw new Error("Unexpected fetch"); });
  dom.window.HTMLElement.prototype.scrollIntoView = () => {};
  dom.window.eval(script);
  return dom;
}
function fill(dom, names = Object.keys(values)) {
  for (const name of names) dom.window.document.querySelector(`[name="${name}"]`).value = values[name];
}
const tick = () => new Promise((resolve) => setImmediate(resolve));

test("single-page registration keeps all sections visible and focuses the first invalid field", () => {
  const dom = setup();
  assert.ok(Array.from(dom.window.document.querySelectorAll("fieldset")).every((section) => !section.hidden));
  assert.equal(dom.window.document.querySelector('button[type="submit"]').hidden, false);
  dom.window.document.querySelector("form").dispatchEvent(new dom.window.Event("submit", {cancelable: true}));
  assert.equal(dom.window.document.activeElement.name, "full_name");
  assert.equal(dom.window.document.querySelector('[name="full_name"]').getAttribute("aria-describedby"), "id_full_name_error");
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

test("lookup error leaves manual entry available, then backend error focuses CEP without clearing data", async () => {
  let mode = "lookup";
  const dom = setup(async () => mode === "lookup" ? ({ok: false, json: async () => ({message: "CEP não encontrado. Preencha manualmente."})}) :
    ({ok: false, json: async () => ({errors: {postal_code: ["CEP inválido"]}})}));
  const {window} = dom; const cep = window.document.querySelector('[name="postal_code"]');
  cep.value = "01001-000"; cep.dispatchEvent(new window.Event("blur"));
  await tick(); await tick();
  assert.match(window.document.querySelector("[data-postal-code-status]").textContent, /manualmente/);
  assert.equal(window.document.querySelector('[name="street"]').disabled, false);
  fill(dom); window.document.querySelector('[name="terms_accepted"]').checked = true;
  mode = "submit";
  window.document.querySelector("form").dispatchEvent(new window.Event("submit", {cancelable: true}));
  await tick(); await tick();
  assert.equal(window.document.activeElement.name, "postal_code");
  assert.equal(window.document.querySelector('[name="password1"]').value, values.password1);
  window.close();
});

test("invalid or incomplete CEP prevents sending registration even when submit is triggered directly", () => {
  const dom = setup(); fill(dom); dom.window.document.querySelector('[name="terms_accepted"]').checked = true;
  dom.window.document.querySelector('[name="postal_code"]').value = "123";
  dom.window.document.querySelector("form").dispatchEvent(new dom.window.Event("submit", {cancelable:true}));
  assert.equal(dom.window.document.activeElement.name, "postal_code");
  dom.window.close();
});

test("password feedback starts empty and lists only unmet rules while typing", () => {
  const dom = setup(); const {window} = dom;
  const password = window.document.querySelector('[name="password1"]');
  const feedback = window.document.querySelector("#id_password1_error");
  const input = (value) => { password.value = value; password.dispatchEvent(new window.Event("input")); };
  assert.equal(feedback.textContent, "");
  input("123");
  assert.equal(feedback.querySelectorAll("ul > li").length, 2);
  assert.match(feedback.textContent, /12 caracteres/);
  input("123456789012");
  assert.equal(feedback.querySelectorAll("li").length, 1);
  assert.doesNotMatch(feedback.textContent, /12 caracteres/);
  input("Muito-Segura-2026!");
  assert.equal(feedback.childElementCount, 0);
  assert.equal(password.hasAttribute("aria-invalid"), false);
  input("curta"); input("");
  assert.equal(feedback.childElementCount, 0);
  window.close();
});

test("password similarity updates when personal data changes and confirmation errors disappear when corrected", () => {
  const dom = setup(); const {window} = dom;
  const password = window.document.querySelector('[name="password1"]');
  const name = window.document.querySelector('[name="full_name"]');
  const confirmation = window.document.querySelector('[name="password2"]');
  name.value = "Martins"; password.value = "Martins-Segura-2026!";
  password.dispatchEvent(new window.Event("input"));
  assert.match(window.document.querySelector("#id_password1_error").textContent, /nome e e-mail/);
  name.value = "Ana Pereira"; name.dispatchEvent(new window.Event("input"));
  assert.equal(window.document.querySelector("#id_password1_error").textContent, "");
  confirmation.value = "Diferente"; confirmation.dispatchEvent(new window.Event("input"));
  assert.match(window.document.querySelector("#id_password2_error").textContent, /não coincidem/);
  confirmation.value = password.value; confirmation.dispatchEvent(new window.Event("input"));
  assert.equal(window.document.querySelector("#id_password2_error").textContent, "");
  window.close();
});

test("backend password rules appear as a compact list without clearing the entered password", async () => {
  const dom = setup(async () => ({ok: false, json: async () => ({errors: {password1: ["Esta senha é muito comum."]}})}));
  fill(dom); dom.window.document.querySelector('[name="terms_accepted"]').checked = true;
  dom.window.document.querySelector("form").dispatchEvent(new dom.window.Event("submit", {cancelable: true}));
  await tick(); await tick();
  const list = dom.window.document.querySelector("#id_password1_error ul");
  assert.equal(list.children.length, 1);
  assert.match(list.textContent, /muito comum/);
  assert.equal(dom.window.document.activeElement.name, "password1");
  assert.equal(dom.window.document.querySelector('[name="password1"]').value, values.password1);
  dom.window.close();
});
