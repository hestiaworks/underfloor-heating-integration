#!/usr/bin/env node
/**
 * Render the underfloor heating page against a stand-in Home Assistant (fixture.js) and
 * take its picture, at desktop and phone width.
 *
 *   NODE_PATH=<dir with playwright> node tools/preview/preview.mjs --tab Now --out /tmp/now
 *
 * Writes <out>-desktop.png and <out>-phone.png (iPhone width, WebKit). It
 * proves the page renders and how it looks, not that the websocket is right.
 */
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const { webkit, devices } = require("playwright");
const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "../../custom_components/underfloor_heating/frontend");
const args = process.argv.slice(2);
const opt = (n, d) => { const i = args.indexOf(`--${n}`); return i >= 0 ? args[i + 1] : d; };
const tab = opt("tab", "Now");
const setup = opt("setup", "");
const edit = opt("edit", "");
const pick = opt("pick", "");
const out = opt("out", "/tmp/underfloor-heating");
// Fonts as data URIs: a page loaded with setContent may not read file:// URLs.
const page = readFileSync(resolve(ROOT, "underfloor-heating-page.js"), "utf8").replace(
  /url\('\/underfloor_heating\/frontend\/fonts\/([^']+)'\)/g,
  (_m, f) => `url('data:font/woff2;base64,${readFileSync(resolve(ROOT, "fonts", f)).toString("base64")}')`);
const html = `<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><body style="margin:0;background:#0E1012">
<script>${readFileSync(resolve(HERE, "fixture.js"), "utf8")}</script>
<script>${page}</script>
<underfloor-heating-page></underfloor-heating-page>
<script>const el=document.querySelector('underfloor-heating-page'); el.hass=window.PREVIEW_HASS;
setTimeout(()=>{ if ('${tab}'!=='Now') el._set({tab:'${tab}'}); }, 300);
setTimeout(()=>{ if ('${edit}') { el._s.editLoop = Number('${edit}'); el._s.pk = '${pick}' || null; el._render(); } }, 700);
setTimeout(()=>{ ${opt("js", "")} ; el._render(); }, 900);
setTimeout(()=>{ if ('${setup}') { el._draft = JSON.parse(JSON.stringify(el._settings)); el._s.setup = Number('${setup}'); el._s.guide = '${opt("guide", "")}' || null; el._s.cal = Number('${opt("cal", "2")}'); el._s.calStarted = '${opt("started", "1")}' === '1'; el._render(); } }, 500);</script>`;
const browser = await webkit.launch();
for (const [name, ctx] of [["desktop", { viewport: { width: 1280, height: 900 } }], ["phone", devices["iPhone 13"]]]) {
  const context = await browser.newContext(ctx);
  const p = await context.newPage();
  await p.setContent(html, { waitUntil: "load" });
  await p.waitForTimeout(1200);
  const sw = await p.evaluate(() => document.documentElement.scrollWidth);
  await p.screenshot({ path: `${out}-${name}.png`, fullPage: true });
  console.log(name, "scrollWidth", sw);
  await context.close();
}
await browser.close();
