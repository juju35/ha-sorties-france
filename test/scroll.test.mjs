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

// At 400 px the pill is on a line of its own: measuring it again takes its class off and puts it back.
for (const [type, width] of [["sorties-card", 480], ["sorties-card", 400], ["sorties-mini-card", 480], ["sorties-mini-card", 400]])
  test(`${type}, ${width} px: redrawn in place, the page where it was`, async (t) => {
    if (skip) return t.skip(skip);
    const page = await browser.newPage({ viewport: { width, height: 500 } });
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
      // Measured before <ha-card> has drawn its slot, the pill is put right when the browser reports the card's size: after
      // these frames at times in Safari's engine, where it would count as a change
      el._hold(() => el._fitPill());
      window.scrollTo(0, 1e6);
      await frame();
      const y = window.scrollY;
      const height = el.offsetHeight;
      const card = el.shadowRoot.querySelector("ha-card");
      let changes = 0;
      new MutationObserver((l) => {
        changes += l.filter((m) => m.type !== "attributes").length;
        // The pill is measured at each draw, and again when the browser reports the card's size (late at times in Safari's
        // engine): its classes leave and come back. Each attribute is what it was before the first of these, or a change
        const was = new Map();
        for (const m of l) if (m.type === "attributes") was.set(m.target, { [m.attributeName]: m.oldValue, ...was.get(m.target) });
        for (const [node, old] of was) changes += Object.entries(old).filter(([name, value]) => node.getAttribute(name) !== value).length;
      }).observe(el.shadowRoot, { childList: true, subtree: true, attributes: true, attributeOldValue: true, characterData: true });
      el._hold(() => el._fitPill());
      for (let i = 0; i < 100; i++) el.hass = { ...hass, states: { ...hass.states, "sensor.elsewhere": { state: String(i) } } };
      hass.connection.receive(window.mockData());
      await frame();
      const still = changes;
      // Another outing in the place of the first: drawn, in the same card
      const data = structuredClone(window.mockData());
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

// What the pill needs to be measured must not show: a title as long as the row puts the pill on its own line, in the flow.
for (const type of ["sorties-card", "sorties-mini-card"])
  test(`${type}: with the classic header, the page stays where it was as the minutes go by; nothing new, nothing drawn`, async (t) => {
    if (skip) return t.skip(skip);
    const page = await browser.newPage({ viewport: { width: 480, height: 500 } });
    await page.clock.setFixedTime(new Date(NOW));
    await page.setContent("<!doctype html><body style='margin:0;font-family:Arial'><div style='height:900px'></div><div id='root'></div></body>");
    for (const content of [HA_CARD, mock, source]) await page.addScriptTag({ content });
    await page.evaluate(async (type) => {
      document.scrollingElement.style.overflowAnchor = "none";
      window.el = document.createElement(type);
      window.el.setConfig({ type: `custom:${type}`, illustration: false, title: "The longest title a card of outings has ever had" });
      window.hass = window.mockHass();
      window.el.hass = window.hass;
      document.getElementById("root").append(window.el);
      await new Promise((r) => setTimeout(r, 100));
      window.scrollTo(0, 1e6);
      await new Promise((r) => setTimeout(r, 50));
      window.before = [window.scrollY, window.el.offsetHeight];
      window.renders = 0;
      const render = window.el._render.bind(window.el);
      window.el._render = () => {
        window.renders++;
        return render();
      };
    }, type);
    for (let i = 1; i <= 3; i++) {
      await page.clock.setFixedTime(new Date(NOW + i * 60000));
      await page.evaluate(() => {
        window.el.hass = { ...window.hass };
      });
    }
    const r = await page.evaluate(() => {
      const minutes = window.renders;
      for (let i = 0; i < 20; i++) window.hass.connection.receive(window.mockData());
      return {
        below: !!window.el.shadowRoot.querySelector(".titles.below"),
        minutes,
        again: window.renders - minutes,
        same: [window.scrollY, window.el.offsetHeight].join() === window.before.join(),
        left: window.el.style.minHeight,
      };
    });
    assert.deepEqual(r, { below: true, minutes: 3, again: 0, same: true, left: "" });
    await page.close();
  });
