const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { test } = require("node:test");
const { JSDOM } = require("jsdom");

const source = fs.readFileSync(path.join(__dirname, "../../static/bidxchange/js/team.js"), "utf8");

function page() {
  const dom = new JSDOM(`<details id="team-role-guide"><summary id="team-role-guide-title">Cargos</summary></details>
    <a href="#team-role-guide-title" data-team-guide-link>Ajuda</a>
    <details class="team-member__manage"><summary>Gerenciar Ana</summary><select><option>Membro</option></select></details>
    <details class="team-member__manage"><summary>Gerenciar Bruno</summary></details>`, { runScripts: "outside-only" });
  dom.window.HTMLElement.prototype.scrollIntoView = function () {};
  dom.window.eval(source);
  return dom;
}

test("ajuda abre o guia e leva o foco ao resumo, sem mudar a página", () => {
  const dom = page();
  try {
    const document = dom.window.document;
    document.querySelector("a").click();
    assert.equal(document.querySelector("details").open, true);
    assert.equal(document.activeElement.id, "team-role-guide-title");
    assert.equal(dom.window.location.hash, "");
  } finally { dom.window.close(); }
});

test("somente um gerenciamento fica aberto e Escape devolve o foco", () => {
  const dom = page();
  try {
    const panels = [...dom.window.document.querySelectorAll(".team-member__manage")];
    panels[0].open = true;
    panels[1].open = true;
    panels[1].dispatchEvent(new dom.window.Event("toggle"));
    assert.equal(panels[0].open, false);
    panels[1].dispatchEvent(new dom.window.KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    assert.equal(panels[1].open, false);
    assert.equal(dom.window.document.activeElement, panels[1].querySelector("summary"));
  } finally { dom.window.close(); }
});
