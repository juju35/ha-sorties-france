// The page does not move, and nothing is drawn for nothing (Chromium; skipped without one, except in CI): scrolled to its
// end, it stays there when the card is drawn again, and a hundred updates of the house change no node. Without the browser's
// scroll anchoring, which hides a jump in Chromium, and with a <ha-card> that draws its slot a microtask late, as Home
// Assistant's.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { after, before, test } from "node:test";
import { NOW } from "../scripts/screenshots/mock.mjs";
import { source } from "./source.mjs";

const mock = `{\n${readFileSync(new URL("../scripts/screenshots/mock.mjs", import.meta.url), "utf8").replace(/^export /gm, "")}\nwindow.mockHass = mockHass; window.mockData = mockData;\n}`;
const HA_CARD = `customElements.define("ha-card", class extends HTMLElement { constructor() { super(); this.attachShadow({ mode: "open" });
  Promise.resolve().then(() => { this.shadowRoot.innerHTML = "<style>:host{display:block}</style><slot></slot>"; }); } });`;

let browser;
let skip = false;
before(async () => {
  try {
    const { chromium, webkit } = await import("playwright");
    // BROWSER=webkit: the same checks in Safari's engine
    browser = process.env.BROWSER === "webkit" ? await webkit.launch() : await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
  } catch (err) {
    if (process.env.CI) throw err;
    skip = `Chromium not available: ${err.message.split("\n")[0]}`;
  }
});
after(() => browser?.close());

for (const type of ["sorties-card", "sorties-mini-card"])
  test(`${type}: redrawn in place, the page where it was`, async (t) => {
    if (skip) return t.skip(skip);
    const page = await browser.newPage({ viewport: { width: 480, height: 500 } });
    await page.clock.setFixedTime(new Date(NOW));
    await page.setContent("<!doctype html><body style='margin:0;font-family:Arial'><div style='height:900px'></div><div id='root'></div></body>");
    for (const content of [HA_CARD, mock, source]) await page.addScriptTag({ content });
    const r = await page.evaluate(async (type) => {
      const frame = async (n = 3) => {
        while (n--) await new Promise(requestAnimationFrame);
      };
      document.scrollingElement.style.overflowAnchor = "none";
      const hass = window.mockHass();
      const mount = async () => {
        const el = document.createElement(type);
        el.setConfig({ type: `custom:${type}` });
        el.hass = hass;
        document.getElementById("root").replaceChildren(el);
        return el;
      };
      let el = await mount();
      await frame();
      window.scrollTo(0, 1e6);
      await frame();
      const y = window.scrollY;
      const height = el.offsetHeight;
      const card = el.shadowRoot.querySelector("ha-card");
      let changes = 0;
      new MutationObserver((l) => {
        // The pill is measured at each draw: a class put back as it was is no change
        changes += l.filter((m) => m.type !== "attributes" || m.oldValue !== m.target.getAttribute(m.attributeName)).length;
      }).observe(el.shadowRoot, { childList: true, subtree: true, attributes: true, attributeOldValue: true, characterData: true });
      for (let i = 0; i < 100; i++) el.hass = { ...hass, states: { ...hass.states, "sensor.elsewhere": { state: String(i) } } };
      hass.connection.receive(window.mockData());
      await frame();
      const still = changes;
      // Another outing in the place of the first: drawn, in the same card
      const data = window.mockData();
      data.outings[0] = { ...data.outings[0], title: "Flea market" };
      hass.connection.receive(data);
      await frame();
      const out = { scrolled: y > 0, still, drawn: changes > 0, same: el.shadowRoot.querySelector("ha-card") === card, moved: window.scrollY - y, grown: el.offsetHeight - height };
      // Built again, as at a change of view: whole at once
      el = await mount();
      out.again = el.offsetHeight === 0 ? null : el.offsetHeight - height;
      await frame();
      out.settled = el.offsetHeight - height;
      return out;
    }, type);
    assert.deepEqual({ ...r, again: 0 }, { scrolled: true, still: 0, drawn: true, same: true, moved: 0, grown: 0, again: 0, settled: 0 });
    await page.close();
  });

for (const width of [260, 300, 440, 480, 900])
  test(`the pills stay where they are when types are chosen, ${width} px`, async (t) => {
    if (skip) return t.skip(skip);
    const page = await browser.newPage({ viewport: { width, height: 900 } });
    await page.clock.setFixedTime(new Date(NOW));
    await page.setContent("<!doctype html><body style='margin:0;font-family:Arial'><div id='root'></div></body>");
    for (const content of [HA_CARD, mock, source]) await page.addScriptTag({ content });
    const seen = await page.evaluate(async () => {
      const el = document.createElement("sorties-card");
      el.setConfig({ type: "custom:sorties-card" });
      el.hass = window.mockHass({ state: "days" });
      document.getElementById("root").append(el);
      const frame = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
      const click = async (sel) => {
        el.shadowRoot.querySelector(sel).dispatchEvent(new MouseEvent("click", { bubbles: true, composed: true, detail: 1 }));
        await frame();
      };
      const places = () => [...el.shadowRoot.querySelectorAll(".fpill")].map((p) => [p.offsetLeft, p.offsetTop, p.offsetWidth, p.offsetHeight].join()).join(" ");
      await frame();
      await click('[data-action="types"]');
      const out = [places()];
      for (const kind of ["market", "music", "cinema"]) {
        await click(`[data-action="type"][data-arg="${kind}"]`);
        out.push(places());
      }
      return out;
    });
    // As high as one another, the greyed ones too
    assert.equal(new Set(seen[0].split(" ").map((p) => p.split(",")[3])).size, 1, seen[0]);
    assert.deepEqual(new Set(seen).size, 1, seen.join("\n"));
    await page.close();
  });
