import { mkdir, readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import path from "node:path";
import * as sass from "sass";
import { build } from "esbuild";
import { PurgeCSS } from "purgecss";

const root = fileURLToPath(new URL("../", import.meta.url));
const destination = path.join(root, "static/ui/vendor/bootstrap");
const check = process.argv.includes("--check");
const banner = "/*! Bootstrap 5.3.8 | MIT | Build seletivo BidXchange: npm run build:ui */";

const css = sass.compile(path.join(root, "frontend/ui/bootstrap.scss"), {
  loadPaths: [path.join(root, "node_modules")],
  style: "compressed",
  // The version banner precedes this output; do not emit a BOM mid-file.
  charset: false,
  // Bootstrap 5.3 still uses the Sass import API internally.
  silenceDeprecations: ["import", "global-builtin", "color-functions", "if-function"],
  quietDeps: true,
}).css;
const js = await build({
  absWorkingDir: root,
  entryPoints: [path.join(root, "frontend/ui/bootstrap.js")],
  tsconfigRaw: {},
  bundle: true,
  minify: true,
  format: "iife",
  globalName: "bootstrap",
  target: ["es2020"],
  write: false,
  legalComments: "inline",
});
// Only Bootstrap is trimmed. Keep all interactive states and form variants;
// application CSS remains authored and reviewed independently.
const [trimmed] = await new PurgeCSS().purge({
  content: [
    "templates/**/*.html",
    "accounts/templatetags/*.py",
    "accounts/static/**/*.js",
    "bidxchange/static/**/*.js",
    "static/ui/js/**/*.js",
  ].map((pattern) => path.join(root, pattern).replaceAll("\\", "/")),
  css: [{ raw: css }],
  safelist: {
    standard: ["show", "showing", "hiding", "fade", "active", "disabled", "is-invalid", "is-valid", "was-validated", "bootstrap-ready"],
    greedy: [/offcanvas/, /form-control/, /form-select/, /form-check/, /form-range/, /input-group/, /invalid-feedback/, /valid-feedback/, /alert/, /status-badge--/, /spinner-border/],
  },
  dynamicAttributes: ["aria-modal", "aria-expanded", "data-bs-theme"],
});
const license = await readFile(path.join(root, "node_modules/bootstrap/LICENSE"), "utf8");
const files = new Map([
  ["bootstrap.min.css", `${banner}\n${trimmed.css}\n`],
  ["bootstrap.min.js", `${banner}\n${js.outputFiles[0].text}`],
  ["LICENSE", license.replace(/\r\n/g, "\n")],
]);

if (!check) await mkdir(destination, { recursive: true });
for (const [name, content] of files) {
  const target = path.join(destination, name);
  if (check) {
    const existing = await readFile(target, "utf8").catch(() => "");
    if (existing.replace(/\r\n/g, "\n") !== content) {
      throw new Error(`${name} está desatualizado. Execute npm run build:ui.`);
    }
  } else {
    await writeFile(target, content);
  }
  console.log(`${check ? "Verificado" : "Gerado"}: ${name} (${Buffer.byteLength(content)} bytes)`);
}
