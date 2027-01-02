import assert from "node:assert/strict";
import { test } from "node:test";
import { mockData, mockHass, NOW } from "../scripts/screenshots/mock.mjs";
import { load } from "./load.mjs";

const mc = load(["audienceOf", "daysOf", "distancesOf", "forChildren", "placesOf", "weekendOf", "follow", "store", "STRINGS", "ICONS", "sceneSvg", "sceneStyle", "skySvg", "SortiesCard", "SortiesMiniCard", "SortiesMiniCardEditor"]);
const plain = (x) => JSON.parse(JSON.stringify(x));
const ZONE = "Europe/Paris";

// A card on the page, its outings received.
const card = async (Cls, config = {}, hass = mockHass(), now = NOW) => {
  mc.store.places.clear();
  const el = new Cls();
  el._now = () => now;
  el._config = { type: "custom:x", ...config };
  el._hass = hass;
  el._drawn = 0;
  el._update = () => {
    el._drawn++;
    el._collect();
  };
  el._collect();
  el._loadData();
  await new Promise((r) => setImmediate(r));
  el._collect();
  return el;
};
const text = (html) => html.replace(/<style>[\s\S]*?<\/style>/g, "").replace(/<svg[\s\S]*?<\/svg>/g, "").replace(/<[^>]+>/g, " ").replaceAll("&#39;", "'").replace(/\s+/g, " ");
const said = (el) => text(el._render());
const click = (el, action, arg = "") => el._click({ composedPath: () => [{ dataset: { action, arg } }], detail: 1 });
const has = (all, parts) => {
  for (const s of parts) assert.ok(all.includes(s), `${s} in ${all}`);
};

test("this weekend, or what is left of it", () => {
  assert.deepEqual(plain(mc.weekendOf("2026-12-23")), ["2026-12-26", "2026-12-27"]);
  assert.deepEqual(plain(mc.weekendOf("2026-12-26")), ["2026-12-26", "2026-12-27"]);
  assert.deepEqual(plain(mc.weekendOf("2026-12-27")), ["2026-12-27"]);
  assert.deepEqual(plain(mc.weekendOf("2026-12-28")), ["2027-01-02", "2027-01-03"]);
});

test("who an outing is for: nothing is said without an age, and it is not told to children", () => {
  const who = (a, b) => mc.audienceOf({ age_min: a, age_max: b })?.key ?? null;
  assert.deepEqual([who(null, null), who(0, 99), who(null, 99), who(4, null), who(6, 10), who(18, null), who(8, 99)], [null, "everyone", "everyone", "from_age", "ages", "adults", "from_age"]);
  const kids = (a, b) => mc.forChildren({ age_min: a, age_max: b });
  assert.deepEqual([kids(null, null), kids(0, 99), kids(6, 10), kids(18, null)], [false, true, true, false]);
});

test("the days: over is out, begun before is today, the exhibitions last", () => {
  const { outings } = mockData("days");
  const days = (over = {}) => plain(mc.daysOf(outings, { now: NOW, zone: ZONE, weekend: true, children: false, km: null, ...over })).map(([d, l]) => [d.slice(8), l.map((o) => o.id)]);
  assert.deepEqual(days(), [["26", ["market", "tales", "maps-26"]], ["27", ["glass", "band", "maps-27"]]]);
  assert.deepEqual(days({ now: Date.parse("2026-12-26T14:00:00+01:00") })[0], ["26", ["tales", "maps-26"]]);
  assert.deepEqual(days({ children: true, km: 5 }), [["26", ["market", "tales"]]]);
  const long = [{ id: "x", start: "2026-12-24T10:00:00+01:00", end: "2026-12-26T18:00:00+01:00", km: 1, age_min: null, age_max: null, long_run: false }];
  assert.equal(mc.daysOf(long, { now: NOW, zone: ZONE, weekend: true })[0][0], "2026-12-26");
  // Late in the evening overseas, it is still the day there.
  assert.equal(mc.daysOf(long, { now: Date.parse("2026-12-26T02:00:00Z"), zone: "America/Guadeloupe" })[0][0], "2026-12-25");
});

test("the full card: the weekend by day, the filters", async () => {
  const el = await card(mc.SortiesCard);
  has(said(el), ["Outings", "4 this weekend", "Within 20 km", "Today, Saturday, December 26", "Farmers' market", "9:00 AM to 1:00 PM · Town hall square", "Everyone", "3:00 PM · Village hall", "From 4 years", "Tomorrow, Sunday, December 27", "6 to 10 years", "12 km"]);
  click(el, "filter", "km");
  el._collect();
  has(said(el), ["Within 10 km", "Brass band"]);
  assert.doesNotMatch(said(el), /stained glass/);
  for (const _ of [1, 2, 3]) click(el, "filter", "km");
  el._collect();
  assert.match(said(el), /stained glass/);
  click(el, "filter", "weekend");
  el._collect();
  assert.equal(el._data.weekend, false);
  assert.doesNotMatch(await card(mc.SortiesCard, { show_filters: false }).then((x) => x._render()), /class="fpill/);
});

test("the types: unfolded by their pill, several at once, the card's own at first", async () => {
  const el = await card(mc.SortiesCard);
  const types = () => [...el._render().matchAll(/data-action="type" data-arg="(\w+)" aria-pressed="(\w+)"/g)].map((m) => `${m[1]}${m[2] === "true" ? "+" : ""}`).join();
  assert.equal(types(), "");
  click(el, "types");
  assert.equal(types(), "market,workshop,music,show");
  click(el, "type", "music");
  has(said(el), ["Music", "1 this weekend", "Brass band"]);
  assert.doesNotMatch(said(el), /Farmers/);
  click(el, "type", "market");
  has(said(el), ["Farmers"]);
  assert.match(el._render(), /aria-label="Types · Markets, Music"[^>]*><span class="icon count">2</);
  assert.equal(types(), "market+,workshop,music+,show");
  click(el, "type", "music");
  click(el, "type", "market");
  assert.match(said(el), /4 this weekend/);
  const own = await card(mc.SortiesCard, { kinds: ["cinema", "nonsense"] });
  has(said(own), ["with these filters"]);
  assert.match(own._render(), /aria-label="Types · Cinema"/);
  click(own, "types");
  assert.match(own._render(), /data-arg="cinema" aria-pressed="true"/, "a type chosen stays, even with nothing of it");
  has(said(await card(mc.SortiesMiniCard, { kinds: "workshop" })), ["Paper stained glass"]);
});

test("the types without an outing under the other filters are greyed, in their place", async () => {
  const el = await card(mc.SortiesCard, {}, mockHass({ state: "days" }));
  click(el, "types");
  const grey = () => [...el._render().matchAll(/class="fpill([^"]*)" data-key="t-(\w+)"/g)].map((m) => `${m[1].includes("hollow") ? "-" : ""}${m[2]}`).join();
  assert.equal(grey(), "market,workshop,music,show,-cinema,exhibition,-nature,-party");
  // The types chosen do not grey the others
  click(el, "type", "music");
  assert.equal(grey(), "market,workshop,music,show,-cinema,exhibition,-nature,-party");
  click(el, "filter", "weekend");
  assert.equal(grey(), "market,workshop,music,show,cinema,exhibition,nature,party");
  click(el, "filter", "children");
  assert.match(grey(), /-cinema/);
});

test("a crowded day shows five outings, then the others", async () => {
  const el = await card(mc.SortiesCard, {}, mockHass({ state: "crowd" }));
  assert.equal((el._render().match(/class="tile out"/g) || []).length, 7);
  has(said(el), ["5 more"]);
  click(el, "fold", "2026-12-26");
  assert.equal((el._render().match(/class="tile out"/g) || []).length, 12);
});

test("an outing: its details, only an https page, added once", async () => {
  const calls = [];
  const el = await card(mc.SortiesCard, {}, mockHass({ calls }));
  click(el, "more", "tales");
  has(said(el), ["A storyteller", "Free, booking advised.", "Village hall, Saint-Exemple", "Event page", "In the calendar"]);
  assert.match(el._render(), /href="https:\/\/openagenda\.com\/example\/events\/tales"/);
  el._data.byId.get("tales").url = "https://www.google.com/maps/dir/?api=1&destination=48.12000,-1.68000";
  const dirHtml = el._render();
  assert.match(dirHtml, /href="https:\/\/www\.google\.com\/maps\/dir\/\?api=1&amp;destination=48\.12000,-1\.68000"/);
  assert.match(dirHtml, />Directions</);
  assert.doesNotMatch(dirHtml, />Event page</);
  el._data.byId.get("tales").url = "javascript:alert(1)";
  assert.doesNotMatch(el._render(), /href=/);
  el._detail = null;
  click(el, "add", "market");
  click(el, "add", "market");
  await new Promise((r) => setImmediate(r));
  assert.deepEqual(plain(calls), [["sorties_france", "add_to_calendar", { entity_id: "calendar.outings", event: "market" }]]);
  const refused = await card(mc.SortiesCard, {}, mockHass({ fail: true }));
  click(refused, "add", "market");
  await new Promise((r) => setImmediate(r));
  assert.match(said(refused), /not allowed/);
});

test("no button for who may not write in the calendar, the tick stays", async () => {
  const html = (await card(mc.SortiesCard, {}, mockHass({ canAdd: false })))._render();
  assert.doesNotMatch(html, /data-action="add"/);
  assert.equal((html.match(/class="add done"/g) || []).length, 1);
});

test("nothing on, no answer, nothing received yet, no place", async () => {
  has(said(await card(mc.SortiesCard, {}, mockHass({ state: "quiet" }))), ["Nothing this weekend", "with these filters"]);
  has(said(await card(mc.SortiesCard, { weekend: false }, mockHass({ state: "quiet" }))), ["Nothing in the coming days"]);
  has(said(await card(mc.SortiesCard, {}, mockHass({ state: "off" }))), ["Offline", "The open data does not answer."]);
  has(said(await card(mc.SortiesCard, {}, mockHass({ state: "wait" }))), ["Loading"]);
  has(said(await card(mc.SortiesCard, {}, { ...mockHass(), entities: {} })), ["No place found"]);
  has(said(await card(mc.SortiesCard, { place: "calendar.gone" })), ["No place found"]);
});

test("the mini card: the next outing", async () => {
  const at = (iso) => card(mc.SortiesMiniCard, {}, mockHass(), Date.parse(iso)).then(said);
  has(await at("2026-12-26T08:10:00+01:00"), ["Today, 9:00 AM", "Farmers' market"]);
  has(await at("2026-12-26T09:30:00+01:00"), ["Farmers' market"]);
  has(await at("2026-12-26T20:00:00+01:00"), ["Tomorrow, 10:30 AM", "Paper stained glass"]);
  has(await at("2026-12-28T20:00:00+01:00"), ["Nothing in the coming days"]);
  assert.doesNotMatch((await card(mc.SortiesMiniCard))._render(), /class="content"/);
});

test("one subscription for all the cards of a place, closed with the last one", async () => {
  mc.store.places.clear();
  const { connection } = mockHass();
  const drawn = [0, 0];
  const offs = drawn.map((_, i) => mc.follow({ connection }, "calendar.outings", () => drawn[i]++));
  await new Promise((r) => setImmediate(r));
  assert.equal(connection.subscribed, 1);
  // What is received at the subscription, then an update; the same again is not one
  for (let i = 0; i < 2; i++) connection.receive({ ...mockData(), radius: 30 });
  assert.deepEqual(drawn, [2, 1]);
  offs[0]();
  offs[1]();
  await new Promise((r) => setImmediate(r));
  assert.equal(connection.subscribed, 0);
  // Back on the page: what was known is there at once.
  assert.ok(mc.store.places.get("calendar.outings").data);
});

test("a refused subscription is asked again, and a new connection takes a new one", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  globalThis.cardTimers = true;
  t.after(() => delete globalThis.cardTimers);
  const flush = () => new Promise((r) => setImmediate(r));
  mc.store.places.clear();
  const { connection } = mockHass();
  const ready = new Set();
  let up = false;
  let asked = 0;
  const hass = {
    connection: {
      addEventListener: (_, fn) => ready.add(fn),
      removeEventListener: (_, fn) => ready.delete(fn),
      async subscribeMessage(receive, _message, options) {
        asked++;
        assert.equal(options.resubscribe, false);
        if (!up) throw { code: "unknown_command" };
        return connection.subscribeMessage(receive);
      },
    },
  };
  const place = () => mc.store.places.get("calendar.outings");
  const off = mc.follow(hass, "calendar.outings", () => {});
  await flush();
  assert.ok(place().error);
  up = true;
  t.mock.timers.tick(5000);
  await flush();
  assert.equal(asked, 2);
  assert.ok(place().data && !place().error);
  t.mock.timers.tick(600000);
  assert.equal(asked, 2, "taken: no longer asked");
  for (const fn of [...ready]) fn();
  await flush();
  assert.equal(asked, 3);
  assert.equal(ready.size, 1);
  off();
  await flush();
  assert.equal(ready.size, 0);
  // Left while refused: nothing goes on
  up = false;
  mc.follow(hass, "calendar.outings", () => {})();
  await flush();
  t.mock.timers.tick(600000);
  assert.equal(asked, 4);
});

test("what comes from outside is escaped", async () => {
  const hass = mockHass();
  const evil = "<img src=x>";
  const el = await card(mc.SortiesCard, { title: evil }, hass);
  Object.assign(mc.store.places.get("calendar.outings").data.outings[0], { id: evil, title: evil, place: evil, address: evil, about: evil, conditions: evil, kind: evil });
  el._collect();
  assert.doesNotMatch(el._render(), /<img/);
  click(el, "more", evil);
  assert.doesNotMatch(el._render(), /<img/);
});

test("the scene: by day and by night, the date on the board, no id shared between cards", () => {
  for (const night of [false, true]) {
    const svg = mc.skySvg(night) + mc.sceneSvg(night, { day: "SAT", number: "26" });
    assert.match(svg, /SAT<\/text>.*26<\/text>/);
    assert.doesNotMatch(svg, / id="|NaN|undefined/);
    assert.doesNotMatch(mc.sceneStyle(night), /undefined|NaN/);
  }
});

test("the distances of the pill, never past the one of the integration", () => {
  assert.deepEqual(plain(mc.distancesOf(20)), [20, 10, 5, 2]);
  assert.deepEqual(plain(mc.distancesOf(60)), [60, 20, 10, 5]);
  assert.deepEqual(plain(mc.distancesOf(1)), [1]);
});

test("every language has every text, with the same placeholders", () => {
  const en = mc.STRINGS.en;
  const vars = (s) => [...s.matchAll(/\{\w+\}/g)].map((m) => m[0]).sort().join();
  assert.equal(Object.keys(mc.STRINGS).length, 22);
  for (const [l, table] of Object.entries(mc.STRINGS)) {
    assert.deepEqual(Object.keys(table).sort(), Object.keys(en).sort(), l);
    for (const [k, v] of Object.entries(table)) assert.equal(vars(v), vars(en[k]), `${l}.${k}`);
  }
});

test("the editor names every field", () => {
  const ed = new mc.SortiesMiniCardEditor();
  ed.appendChild = () => {};
  ed._hass = mockHass();
  ed._config = { type: "custom:sorties-mini-card", place: "calendar.outings" };
  ed._render();
  const fields = ed._form.schema.flatMap((x) => x.schema ?? [x]);
  for (const name of ["zoom", "children", "distance", "place"]) assert.ok(fields.some((s) => s.name === name), name);
  for (const s of fields) assert.notEqual(ed._form.computeLabel(s), s.name);
});

test("charter: no filled button, a light tint on hover", async () => {
  const css = (await card(mc.SortiesCard))._render().match(/<style>([\s\S]*?)<\/style>/)[1];
  for (const rule of css.matchAll(/\.(?:btn|fpill)(?:\.\w+)?(:hover)? \{([^}]*)\}/g)) {
    const bg = /background: ([^;]+)/.exec(rule[2])?.[1];
    if (!bg || bg === "transparent") continue;
    assert.ok(rule[1], rule[0]);
    assert.ok(Number(/(\d+)%/.exec(bg)[1]) <= 8, rule[0]);
  }
});

test("market products filter and expected producers display only when organisers list them", async () => {
  const hass = mockHass();
  const el = await card(mc.SortiesCard, {}, hass);
  const data = structuredClone(mc.store.places.get("calendar.outings").data);
  const market = {
    ...data.outings[0],
    id: "market-prod",
    title: "Farmers' market",
    kind: "market",
    products: ["vegetables", "cheese"],
    producers: ["Ferme du Moulin", "La Chèvrerie Verte"],
  };
  data.outings[0] = market;
  mc.store.places.get("calendar.outings").data = data;
  el._collect();

  // Producers appear on the market row.
  has(said(el), ["Products", "Producers: Ferme du Moulin, La Chèvrerie Verte"]);

  // Opening the Products filter row filters strictly to matching markets.
  click(el, "products");
  assert.match(el._render(), /data-action="product" data-arg="cheese" aria-pressed="false"/);
  click(el, "product", "cheese");
  has(said(el), ["Farmers' market"]);
  assert.doesNotMatch(said(el), /Brass band/);

  // Detail modal lists both product chips and full producer names.
  click(el, "more", market.id);
  has(said(el), ["Vegetables", "Cheese", "Producers: Ferme du Moulin, La Chèvrerie Verte"]);

  // Clearing products brings other outings back.
  el._detail = null;
  click(el, "product", "cheese");
  has(said(el), ["Brass band"]);
});
