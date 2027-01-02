// ---------------------------------------------------------------------------
// The full card: the filters, then the outings day by day (a column per day on a wide card), and one in a popup
// ---------------------------------------------------------------------------
import { IllustratedCard } from "./base-card.js";
import { ICONS } from "./core.js";
import { esc, svgIcon } from "./helpers.js";
import { audienceOf, dayOf, daysOf, distancesOf, KINDS, MARKET_PRODUCTS, placesOf, plusDays } from "./outing-data.js";
import { follow, store } from "./store.js";

// The outings of a day before "more", and the days shown.
const DAY_ROWS = 5;
const MAX_CARD_DAYS = 14;
const KIND_LEVELS = { market: "warn", workshop: "teal", music: "info", show: "sleep", cinema: "sleep", reading: "teal", exhibition: "info", nature: "ok", sport: "ok", party: "alert" };

export class SortiesCard extends IllustratedCard {
  static getConfigElement() {
    return document.createElement("sorties-card-editor");
  }

  constructor() {
    super();
    // What the pills say, until the card leaves the page: the options otherwise.
    this._filters = {};
    // The types and market products unfolded under the pills.
    this._typing = false;
    this._prodsOpen = false;
    // The outings being added.
    this._adding = new Set();
    this._onData = () => this._dataChanged();
  }

  setConfig(config) {
    this._filters = {};
    super.setConfig(config);
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    this._filters = {};
    this._typing = false;
    this._prodsOpen = false;
    this._unfollow();
  }

  getCardSize() {
    return this._isFolded() ? 2 : 6;
  }

  _title() {
    return this._t("title");
  }

  // The place shown: the one of the options, else the first by name.
  _find() {
    const places = placesOf(this._hass);
    if (this._config.place) return places.get(this._config.place) ?? null;
    return [...places.values()].sort((a, b) => a.name.localeCompare(b.name))[0] ?? null;
  }

  // What the render depends on: language, theme, the registries, the state of the place's calendar, the minute.
  _signature() {
    const h = this._hass;
    if (h.entities !== this._entities || h.devices !== this._devices || this._config !== this._from) {
      this._entities = h.entities;
      this._devices = h.devices;
      this._from = this._config;
      this._place = this._find();
    }
    return [h.language, h.locale, h.themes?.darkMode, h.devices, h.entities, h.states?.[this._place?.id]?.state === "unavailable", Math.floor(this._now() / 60000)];
  }

  _zone() {
    const h = this._hass;
    return h.locale?.time_zone === "local" ? undefined : h.config?.time_zone;
  }

  // Follows the outings of the place while the card is on the page.
  _loadData() {
    const id = this._place?.id ?? null;
    if (this._followed === id) return;
    this._unfollow();
    this._followed = id;
    if (id) this._stop = follow(this._hass, id, this._onData);
  }

  _unfollow() {
    this._stop?.();
    this._stop = null;
    this._followed = null;
  }

  _filter(name) {
    if (name in this._filters) return this._filters[name];
    if (name === "km") return Number(this._config.distance) || null;
    if (name === "kinds") return [this._config.kinds ?? []].flat().filter((k) => KINDS.includes(k));
    if (name === "products") return [];
    return name === "weekend" ? this._config.weekend !== false : this._config.children === true;
  }

  _collect() {
    this._signature();
    const place = this._place && store.places.get(this._place.id);
    const seen = place?.data;
    const now = this._now();
    const zone = this._zone();
    const gone = !!this._place && (this._hass.states?.[this._place.id]?.state === "unavailable" || (!seen && !!place?.error));
    const outings = gone ? [] : (seen?.outings ?? []);
    const radius = seen?.radius ?? null;
    const km = this._filter("km") && radius && this._filter("km") < radius ? this._filter("km") : null;
    const base = { now, zone, children: this._filter("children"), km, kinds: this._filter("kinds"), products: this._filter("products") };
    const weekend = this._filter("weekend");
    const days = daysOf(outings, { ...base, weekend });
    // What the header says does not follow the exhibitions, there every day
    const few = outings.filter((o) => !o.long_run);
    const next = daysOf(few, { ...base, weekend: false })[0]?.[1][0] ?? null;
    this._data = {
      gone,
      waiting: !gone && !seen,
      radius,
      km,
      days,
      weekend,
      next,
      count: daysOf(few, { ...base, weekend: true }).reduce((n, [, list]) => n + list.length, 0),
      today: dayOf(now, zone),
      added: new Set(seen?.added),
      canAdd: !!seen?.can_add,
      // The types there are, and those chosen: a pill does not leave because nothing is left behind it
      types: KINDS.filter((k) => this._filter("kinds").includes(k) || outings.some((o) => o.kind === k)),
      // Those with an outing under the other filters; the others are greyed, in their place
      found: new Set(daysOf(outings, { ...base, weekend, kinds: null }).flatMap(([, list]) => list.map((o) => o.kind))),
      marketProducts: MARKET_PRODUCTS.filter((p) => this._filter("products").includes(p) || outings.some((o) => o.kind === "market" && o.products?.includes(p))),
      byId: new Map(outings.map((o) => [o.id, o])),
    };
  }

  _emptyText() {
    return this._place ? null : this._t("no_source");
  }

  _level() {
    const { gone, waiting, count } = this._data;
    return gone || waiting ? "na" : count ? "ok" : "na";
  }

  _pillText() {
    const { gone, waiting, count } = this._data;
    if (gone) return this._t("offline");
    if (waiting) return this._t("loading");
    return count ? this._p("this_weekend", count) : this._t("no_weekend");
  }

  _statsText() {
    const { radius, km } = this._data;
    return radius ? [this._t("within", { d: this._km(km ?? radius) })] : [];
  }

  // The date on the poster board: the next outing's, else today's.
  _sceneInfo() {
    const ms = this._data.next ? Math.max(Date.parse(this._data.next.start), this._now()) : this._now();
    return { day: this._date(ms, { weekday: "short" }).replace(".", "").slice(0, 4).toUpperCase(), number: this._date(ms, { day: "numeric" }).replace(/\D/g, "") };
  }

  _km(n) {
    return this._num(n, { style: "unit", unit: "kilometer", maximumFractionDigits: n < 3 ? 1 : 0 });
  }

  _dayName(day) {
    const text = this._dayText(day);
    if (day === this._data.today) return `${this._t("today")}, ${text}`;
    if (day === plusDays(this._data.today, 1)) return `${this._t("tomorrow")}, ${text}`;
    return text;
  }

  // A day given as YYYY-MM-DD: its noon in UTC is that day all over France, overseas too.
  _dayText(day) {
    const options = { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" };
    try {
      return new Intl.DateTimeFormat(this._loc(), options).format(new Date(`${day}T12:00:00Z`));
    } catch (_e) {
      return day;
    }
  }

  // "3:00 PM", with the end when it lasts: a market from 9 to 13. On another day already: until when.
  _when(o) {
    const start = Date.parse(o.start);
    const end = Date.parse(o.end);
    const zone = this._zone();
    if (dayOf(start, zone) < this._data.today && start < this._now()) return this._t("until", { t: this._hour(end) });
    const long = end - start >= 2.5 * 3600000 && dayOf(end - 1, zone) === dayOf(start, zone);
    return long ? this._t("from_to", { a: this._hour(start), b: this._hour(end) }) : this._hour(start);
  }

  _chips(o) {
    const who = audienceOf(o);
    const prods = o.kind === "market" && o.products?.length ? o.products.slice(0, 3).map((p) => `<span class="chip s-warn">${esc(this._t(`p_${p}`))}</span>`).join("") : "";
    return `${o.full ? `<span class="chip s-warn">${esc(this._t("full"))}</span>` : ""}${who ? `<span class="chip s-${who.level}">${esc(this._t(who.key, { a: this._num(who.a ?? 0), b: this._num(who.b ?? 0) }))}</span>` : ""}${prods}<span class="chip s-na">${esc(this._km(o.km))}</span>`;
  }

  // The button that adds an outing to the calendar, a tick once it is there. Hidden from who cannot.
  _addButton(o, wide = false) {
    const { added, canAdd } = this._data;
    if (added.has(o.id)) {
      const text = esc(this._t("added"));
      return wide ? `<span class="btn done s-ok">${svgIcon(ICONS.check)}<span>${text}</span></span>` : `<span class="add done" role="img" title="${text}" aria-label="${text}">${svgIcon(ICONS.check)}</span>`;
    }
    if (!canAdd) return "";
    const wait = this._adding.has(o.id);
    if (wide) return `<span class="s-ok">${this._button("", this._t("add"), { icon: ICONS.add, primary: true, attr: `data-action="add" data-arg="${esc(o.id)}"${wait ? " disabled" : ""}` })}</span>`;
    const label = esc(`${this._t("add")}: ${o.title}`);
    return `<button class="add" data-action="add" data-arg="${esc(o.id)}" title="${esc(this._t("add"))}" aria-label="${label}"${wait ? " disabled" : ""}>${svgIcon(ICONS.add)}</button>`;
  }

  _row(o) {
    const level = KIND_LEVELS[o.kind] ?? "na";
    const producers =
      o.kind === "market" && o.producers?.length
        ? `<span class="sm prod">${esc(this._t("producers_expected", { list: o.producers.slice(0, 3).join(", ") + (o.producers.length > 3 ? ` +${o.producers.length - 3}` : "") }))}</span>`
        : "";
    return `<div class="tile out" data-key="o-${esc(o.id)}"><button class="open" data-action="more" data-arg="${esc(o.id)}"><span class="ci s-${level}">${svgIcon(ICONS[`k_${o.kind}`] ?? ICONS.k_other)}</span><span class="col"><span class="nm">${esc(o.title)}</span><span class="sm">${esc(
      [this._when(o), o.place].filter(Boolean).join(" · "),
    )}</span>${producers}<span class="chips">${this._chips(o)}</span></span></button>${this._addButton(o)}</div>`;
  }

  _day([day, list]) {
    const all = this._open === day;
    const rows = all ? list : list.slice(0, DAY_ROWS);
    const more = list.length - rows.length;
    return `<section class="day" data-key="d-${day}"><h3>${esc(this._dayName(day))}</h3>${rows.map((o) => this._row(o)).join("")}${more ? `<button class="morerows" data-action="fold" data-arg="${day}" aria-expanded="false">${esc(this._p("more", more))}${svgIcon(ICONS.chevron)}</button>` : ""}</section>`;
  }

  _pills() {
    if (this._config.show_filters === false) return "";
    const { radius, km } = this._data;
    const pill = (name, icon, text, on) => `<button class="fpill${on ? " on" : ""}" data-action="filter" data-arg="${name}" aria-pressed="${on}">${icon ? svgIcon(icon) : ""}<span>${esc(text)}</span></button>`;
    const far = radius && distancesOf(radius).length > 1 ? pill("km", ICONS.distance, this._km(km ?? radius), !!km) : "";
    const { types, found, marketProducts } = this._data;
    const chosen = this._filter("kinds");
    // How many are chosen takes the place of the icon: a pill that grew would push the next one, and the list, down
    const mark = chosen.length ? `<span class="icon count">${this._num(chosen.length)}</span>` : svgIcon(ICONS.k_other);
    const says = [this._t("kinds"), types.filter((k) => chosen.includes(k)).map((k) => this._t(`k_${k}`)).join(", ")].filter(Boolean).join(" · ");
    const type = types.length > 1 ? `<button class="fpill${chosen.length ? " on" : ""}" data-action="types" aria-expanded="${this._typing}" aria-label="${esc(says)}" title="${esc(says)}">${mark}<span>${esc(this._t("kinds"))}</span><span class="turn${this._typing ? " up" : ""}">${svgIcon(ICONS.chevron)}</span></button>` : "";
    const choice = type && this._typing ? `<div class="fpills types" role="group" aria-label="${esc(this._t("kinds"))}">${types.map((k) => `<button class="fpill${chosen.includes(k) ? " on" : found.has(k) ? "" : " hollow"}" data-key="t-${k}" data-action="type" data-arg="${k}" aria-pressed="${chosen.includes(k)}">${svgIcon(ICONS[`k_${k}`])}<span>${esc(this._t(`k_${k}`))}</span></button>`).join("")}</div>` : "";
    const chosenProds = this._filter("products");
    const prodMark = chosenProds.length ? `<span class="icon count">${this._num(chosenProds.length)}</span>` : svgIcon(ICONS.k_market);
    const prodBtn = marketProducts.length ? `<button class="fpill${chosenProds.length ? " on" : ""}" data-action="products" aria-expanded="${this._prodsOpen}">${prodMark}<span>${esc(this._t("products_label"))}</span><span class="turn${this._prodsOpen ? " up" : ""}">${svgIcon(ICONS.chevron)}</span></button>` : "";
    const prodChoice = prodBtn && this._prodsOpen ? `<div class="fpills types prods" role="group" aria-label="${esc(this._t("products_label"))}">${marketProducts.map((p) => `<button class="fpill${chosenProds.includes(p) ? " on" : ""}" data-key="p-${p}" data-action="product" data-arg="${p}" aria-pressed="${chosenProds.includes(p)}"><span>${esc(this._t(`p_${p}`))}</span></button>`).join("")}</div>` : "";
    return `<div class="fpills">${pill("weekend", "", this._t("weekend"), this._filter("weekend"))}${pill("children", ICONS.child, this._t("children"), this._filter("children"))}${type}${prodBtn}${far}</div>${choice}${prodChoice}`;
  }

  _body() {
    const { gone, waiting, days, weekend } = this._data;
    if (gone) return `<div class="note s-alert">${esc(this._t("gone"))}</div>`;
    if (waiting) return `<div class="none sm">${esc(this._t("loading"))}</div>`;
    const list = days.length ? `<div class="days">${days.slice(0, MAX_CARD_DAYS).map((d) => this._day(d)).join("")}</div>` : `<div class="none sm">${esc(this._t(weekend ? "none_weekend" : "none"))}</div>`;
    return `${this._pills()}${list}`;
  }

  // One outing: when, where, for whom, what is asked, and its page.
  _detailHtml() {
    const o = this._data.byId.get(this._detail.id);
    if (!o) return "";
    const line = (icon, text) => (text ? `<div class="dl">${svgIcon(icon)}<span>${esc(text)}</span></div>` : "");
    const head = `<span class="ci s-${KIND_LEVELS[o.kind] ?? "na"}">${svgIcon(ICONS[`k_${o.kind}`] ?? ICONS.k_other)}</span><div><h3 id="dlg-title">${esc(o.title)}</h3></div>`;
    // The address often starts with the name of the place
    const where = o.address.startsWith(o.place) ? o.address : [o.place, o.address].filter(Boolean).join(", ");
    const prodChips = o.kind === "market" && o.products?.length > 3 ? `<div class="chips">${o.products.slice(3).map((p) => `<span class="chip s-warn">${esc(this._t(`p_${p}`))}</span>`).join("")}</div>` : "";
    const prodList = o.kind === "market" && o.producers?.length ? line(ICONS.k_market, this._t("producers_expected", { list: o.producers.join(", ") })) : "";
    const body = `<div class="chips">${this._chips(o)}</div>${prodChips}${line(ICONS.clock, `${this._dayName(dayOf(Math.max(Date.parse(o.start), 0), this._zone()))} · ${this._when(o)}`)}${line(ICONS.place, where)}${prodList}${o.about ? `<p class="about">${esc(o.about)}</p>` : ""}${line(ICONS.info, o.conditions)}`;
    // Only an https or geo: navigation address comes from the integration, checked again here.
    const isGeo = /^geo:-?\d+(?:\.\d+)?,-?\d+(?:\.\d+)?(?:\?q=-?\d+(?:\.\d+)?,-?\d+(?:\.\d+)?)?$/.test(o.url);
    const page = /^https:\/\//.test(o.url)
      ? `<a class="btn" href="${esc(o.url)}" target="_blank" rel="noopener noreferrer">${svgIcon(ICONS.open)}<span>${esc(this._t("page"))}</span></a>`
      : isGeo
        ? `<a class="btn" href="${esc(o.url)}">${svgIcon(ICONS.place)}<span>${esc(this._t("directions"))}</span></a>`
        : "";
    return this._dialog("info", head, body, `${page}${this._addButton(o, true)}`);
  }

  async _add(id) {
    if (this._adding.has(id)) return;
    this._adding.add(id);
    this._redraw();
    await this._call("sorties_france", "add_to_calendar", { entity_id: this._place.id, event: id });
    this._adding.delete(id);
    this._redraw();
  }

  _action(action, arg, ev) {
    if (action === "more") this._openDetail({ id: arg }, ev?.detail === 0);
    else if (action === "add") this._add(arg);
    else if (action === "types") {
      this._typing = !this._typing;
      this._redraw();
    } else if (action === "type") {
      const chosen = this._filter("kinds");
      this._filters.kinds = chosen.includes(arg) ? chosen.filter((k) => k !== arg) : [...chosen, arg];
      this._open = null;
      this._redraw();
    } else if (action === "products") {
      this._prodsOpen = !this._prodsOpen;
      this._redraw();
    } else if (action === "product") {
      const chosen = this._filter("products");
      this._filters.products = chosen.includes(arg) ? chosen.filter((p) => p !== arg) : [...chosen, arg];
      this._open = null;
      this._redraw();
    } else if (action === "filter") {
      if (arg === "km") {
        const all = distancesOf(this._data.radius);
        const at = all.indexOf(this._data.km ?? this._data.radius);
        this._filters.km = all[(at + 1) % all.length];
      } else this._filters[arg] = !this._filter(arg);
      this._open = null;
      this._redraw();
    }
  }
}
