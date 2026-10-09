const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { test } = require("node:test");
const { JSDOM } = require("jsdom");

const source = fs.readFileSync(
  path.join(__dirname, "../../static/bidxchange/js/quote-list.js"), "utf8",
);

test("ação superior acompanha a visibilidade do botão dentro da listagem", () => {
  const dom = new JSDOM(`<!doctype html><body>
    <a data-quote-create-fallback hidden>Nova cotação</a>
    <section data-quote-create-switch>
      <div data-quote-create-primary><a>Nova cotação</a></div>
    </section>
  </body>`, { runScripts: "outside-only" });
  const { window } = dom;
  const fallback = window.document.querySelector("[data-quote-create-fallback]");
  const primary = window.document.querySelector("[data-quote-create-primary]");
  let observe;

  window.IntersectionObserver = class {
    constructor(callback) { observe = callback; }
    observe(target) { assert.equal(target, primary); }
  };
  window.eval(source);

  assert.equal(fallback.hidden, true);
  observe([{ isIntersecting: false }]);
  assert.equal(fallback.hidden, false);
  observe([{ isIntersecting: true }]);
  assert.equal(fallback.hidden, true);
  dom.window.close();
});