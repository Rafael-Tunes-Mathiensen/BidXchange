const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const { JSDOM } = require("jsdom");

const interactions = fs.readFileSync(
  path.join(__dirname, "../../../static/ui/js/interactions.js"),
  "utf8",
);

test("a download leaves the form available to save and respects a save in progress", async (t) => {
  const { window } = new JSDOM(`<form method="post">
    <button id="save" type="submit">Salvar</button>
    <button id="download" type="submit" data-submit-download>Baixar</button>
  </form>`, { runScripts: "outside-only", pretendToBeVisual: true });
  t.after(() => window.close());
  const { document } = window;
  window.eval(interactions);
  await new Promise((resolve) => document.addEventListener("DOMContentLoaded", resolve, { once: true }));

  const form = document.querySelector("form");
  const save = document.getElementById("save");
  const download = document.getElementById("download");
  const submit = (submitter) => form.dispatchEvent(
    new window.SubmitEvent("submit", { cancelable: true, submitter }),
  );

  assert.equal(submit(download), true);
  assert.equal(form.dataset.submitting, undefined);
  assert.equal(download.hasAttribute("aria-busy"), false);
  assert.equal(submit(save), true);
  assert.equal(form.dataset.submitting, "true");
  assert.equal(save.getAttribute("aria-busy"), "true");
  assert.equal(submit(download), false);
});
