const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const { JSDOM } = require("jsdom");

const jsRoot = path.join(__dirname, "../../../accounts/static/accounts/js");
const signupScript = fs.readFileSync(path.join(jsRoot, "signup-draft.js"), "utf8");
const categoriesScript = fs.readFileSync(path.join(jsRoot, "supplier-categories.js"), "utf8");
const detailNames = ["full_name", "email", "legal_name", "trade_name", "cnpj", "phone",
  "postal_code", "street", "number", "complement", "district", "city", "state", "password1", "password2"];
const values = {full_name: "Ana Martins", email: "ana@example.com", legal_name: "Esportes Ltda",
  trade_name: "", cnpj: "04.252.011/0001-10", phone: "+5511999999999",
  postal_code: "01001-000", street: "Praça da Sé", number: "S/N", complement: "",
  district: "Sé", city: "São Paulo", state: "SP", password1: "Muito-Segura-2026!", password2: "Muito-Segura-2026!"};

function field(name) {
  const optional = ["trade_name", "complement"].includes(name);
  const attrs = `id="id_${name}" name="${name}" ${optional ? "" : "required"}`;
  const control = name === "state" ? `<select ${attrs}><option value="">Selecione</option><option value="SP">SP</option></select>` :
    `<input ${attrs} type="${name === "email" ? "email" : "text"}">`;
  return `${control}<div id="id_${name}_error" data-field-feedback-container="id_${name}"></div>`;
}

function setup({fetch, draft} = {}) {
  const dom = new JSDOM(`<h2 data-signup-title tabindex="-1">Dados</h2><p data-signup-description>Use os dados</p>
    <div class="auth-trust"><span class="is-current" data-signup-step-indicator="details">02</span>
    <span data-signup-step-indicator="confirm">03</span></div>
    <div data-signup-alert hidden></div>
    <form data-signup-form>
      <div data-signup-step="details" data-step-title="Dados da empresa" data-step-description="Dados oficiais">
        <fieldset>${detailNames.map(field).join("")}</fieldset>
        <button type="button" hidden data-signup-next>Continuar</button>
      </div>
      <div data-signup-step="confirm" data-step-title="Produtos e serviços" data-step-description="O que fornece">
        <button type="button" hidden data-signup-back>Voltar</button>
        <div data-supplier-categories>
          <div id="id_supplier_categories" role="group">
            <input type="checkbox" name="supplier_categories" value="esportes" id="id_supplier_categories_0">
            <input type="checkbox" name="supplier_categories" value="tecnologia" id="id_supplier_categories_1">
            <input type="checkbox" name="has_other_supplier_category" id="id_has_other_supplier_category" data-supplier-other-toggle>
          </div>
          <div id="id_supplier_categories_error" data-field-feedback-container="id_supplier_categories"></div>
          <div data-supplier-other-field>
            <input type="text" name="other_supplier_category" id="id_other_supplier_category" maxlength="100" data-supplier-other>
            <div id="id_other_supplier_category_error" data-field-feedback-container="id_other_supplier_category"></div>
          </div>
        </div>
        <input type="checkbox" name="terms_accepted" id="id_terms_accepted">
        <div id="id_terms_accepted_error" data-field-feedback-container="id_terms_accepted"></div>
        <button type="submit">Criar conta</button>
      </div>
    </form>`,
    {url: "https://bidxchange.example/cadastro/fornecedor/", runScripts: "outside-only", pretendToBeVisual: true});
  dom.window.fetch = fetch || (() => { throw new Error("Unexpected fetch"); });
  dom.window.HTMLElement.prototype.scrollIntoView = () => {};
  if (draft) dom.window.sessionStorage.setItem("bidxchange:signup-draft:v2", JSON.stringify(draft));
  dom.window.eval(categoriesScript);
  dom.window.eval(signupScript);
  return dom;
}

const $ = (dom, selector) => dom.window.document.querySelector(selector);
const fillDetails = (dom) => {
  for (const name of detailNames) $(dom, `[name="${name}"]`).value = values[name];
};
const tick = () => new Promise((resolve) => setImmediate(resolve));
const click = (dom, selector) => $(dom, selector).dispatchEvent(new dom.window.MouseEvent("click", {bubbles: true}));
const submit = (dom) => $(dom, "form").dispatchEvent(new dom.window.Event("submit", {cancelable: true}));

test("supplier registration starts on the details step and hides the other description", () => {
  const dom = setup();
  assert.equal($(dom, '[data-signup-step="details"]').hidden, false);
  assert.equal($(dom, '[data-signup-step="confirm"]').hidden, true);
  assert.equal($(dom, "[data-signup-next]").hidden, false);
  assert.equal($(dom, "[data-supplier-other-field]").hidden, true);
  dom.window.close();
});

test("continue validates only the details step before showing categories", () => {
  const dom = setup();
  click(dom, "[data-signup-next]");
  assert.equal($(dom, '[data-signup-step="confirm"]').hidden, true);
  assert.equal(dom.window.document.activeElement.name, "full_name");
  assert.equal($(dom, "#id_supplier_categories_error").textContent, "");

  fillDetails(dom);
  click(dom, "[data-signup-next]");
  assert.equal($(dom, '[data-signup-step="details"]').hidden, true);
  assert.equal($(dom, '[data-signup-step="confirm"]').hidden, false);
  assert.equal($(dom, "[data-signup-title]").textContent, "Produtos e serviços");
  assert.equal($(dom, '[data-signup-step-indicator="confirm"]').getAttribute("aria-current"), "step");

  click(dom, "[data-signup-back]");
  assert.equal($(dom, '[data-signup-step="details"]').hidden, false);
  assert.equal($(dom, "[data-signup-title]").textContent, "Dados da empresa");
  dom.window.close();
});

test("pressing Enter on the details step advances instead of submitting", () => {
  const dom = setup();
  fillDetails(dom);
  submit(dom);
  assert.equal($(dom, '[data-signup-step="confirm"]').hidden, false);
  dom.window.close();
});

test("final step requires a category or a described other option", async () => {
  let requests = 0;
  const dom = setup({fetch: async () => {
    requests += 1;
    return {ok: false, json: async () => ({non_field_errors: ["Cadastro recebido no teste."]})};
  }});
  fillDetails(dom); click(dom, "[data-signup-next]");
  $(dom, '[name="terms_accepted"]').checked = true;

  submit(dom);
  assert.match($(dom, "#id_supplier_categories_error").textContent, /ao menos uma categoria/);
  assert.equal($(dom, "#id_supplier_categories").getAttribute("aria-invalid"), "true");
  assert.equal(dom.window.document.activeElement.id, "id_supplier_categories_0");

  const toggle = $(dom, "#id_has_other_supplier_category");
  toggle.checked = true; toggle.dispatchEvent(new dom.window.Event("change", {bubbles: true}));
  assert.equal($(dom, "[data-supplier-other-field]").hidden, false);
  submit(dom);
  assert.match($(dom, "#id_other_supplier_category_error").textContent, /Descreva/);
  assert.equal(requests, 0);

  $(dom, '[name="other_supplier_category"]').value = "Instrumentos musicais";
  submit(dom);
  await tick(); await tick();
  assert.equal(requests, 1);
  dom.window.close();
});

test("category choices are kept in the safe draft and restored", () => {
  const first = setup();
  fillDetails(first); click(first, "[data-signup-next]");
  const sports = $(first, "#id_supplier_categories_0");
  sports.checked = true; sports.dispatchEvent(new first.window.Event("change", {bubbles: true}));
  const draft = JSON.parse(first.window.sessionStorage.getItem("bidxchange:signup-draft:v2"));
  assert.deepEqual(draft.supplier_categories, ["esportes"]);
  assert.equal(draft.password1, undefined);
  first.window.close();

  const restored = setup({draft: {...draft, has_other_supplier_category: true, other_supplier_category: "Artes"}});
  assert.equal($(restored, "#id_supplier_categories_0").checked, true);
  assert.equal($(restored, "#id_has_other_supplier_category").checked, true);
  assert.equal($(restored, "[data-supplier-other-field]").hidden, false);
  assert.equal($(restored, '[name="other_supplier_category"]').value, "Artes");
  restored.window.close();
});

test("backend errors on a details field return the user to the first step", async () => {
  const dom = setup({fetch: async () => ({ok: false, json: async () => ({errors: {
    supplier_categories: ["Selecione ao menos uma categoria."], cnpj: ["Este CNPJ já está cadastrado."],
  }})})});
  fillDetails(dom); click(dom, "[data-signup-next]");
  $(dom, "#id_supplier_categories_0").checked = true;
  $(dom, '[name="terms_accepted"]').checked = true;
  submit(dom);
  await tick(); await tick();
  assert.equal($(dom, '[data-signup-step="details"]').hidden, false);
  assert.equal(dom.window.document.activeElement.name, "cnpj");
  assert.match($(dom, "#id_supplier_categories_error").textContent, /ao menos uma categoria/);
  dom.window.close();
});
