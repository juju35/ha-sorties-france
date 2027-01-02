// ---------------------------------------------------------------------------
// From what the integration sends to what the cards show: the days, the filters, who an outing is for
// ---------------------------------------------------------------------------

// The places followed: their calendar, with the name of their device.
export const placesOf = (hass) => {
  const places = new Map();
  for (const e of Object.values(hass?.entities || {})) {
    if (e.platform !== "sorties_france" || !e.entity_id.startsWith("calendar.")) continue;
    const device = hass.devices?.[e.device_id];
    places.set(e.entity_id, { id: e.entity_id, name: device?.name_by_user || device?.name || e.entity_id });
  }
  return places;
};

// A day as YYYY-MM-DD in a time zone.
const dayFormats = new Map();
export const dayOf = (ms, zone) => {
  const key = zone || "";
  if (!dayFormats.has(key)) dayFormats.set(key, new Intl.DateTimeFormat("en-CA", { year: "numeric", month: "2-digit", day: "2-digit", ...(zone ? { timeZone: zone } : {}) }));
  return dayFormats.get(key).format(ms);
};
export const plusDays = (day, n) => {
  const d = new Date(`${day}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
};
// This weekend, or what is left of it.
export const weekendOf = (today) => {
  const week = new Date(`${today}T12:00:00Z`).getUTCDay();
  const sunday = plusDays(today, (7 - week) % 7);
  return week === 0 ? [sunday] : [plusDays(sunday, -1), sunday];
};

// Up to this age, one is a child.
export const CHILD = 12;
// "Everyone" once the ages told go from a small child to an adult. Without an age, nothing is said.
export const audienceOf = ({ age_min: min, age_max: max }) => {
  if (min === null && max === null) return null;
  const from = min ?? 0;
  if (from <= 3 && (max === null || max >= 60)) return { key: "everyone", level: "ok" };
  if (from >= 18) return { key: "adults", level: "na" };
  if (max === null || max >= 60) return { key: "from_age", level: "sleep", a: from };
  return { key: "ages", level: "sleep", a: from, b: max };
};
// Told to suit children: an outing without an age is left out, nothing says it does.
export const forChildren = (o) => (o.age_min !== null || o.age_max !== null) && (o.age_min ?? 0) <= CHILD;

/** The outings to show: not over, then by the filters, grouped by day. The exhibitions come last in their day. */
export const daysOf = (outings, { now, zone, weekend, children, km, kinds, products }) => {
  const days = new Map();
  const only = weekend ? weekendOf(dayOf(now, zone)) : null;
  for (const o of outings) {
    if (Date.parse(o.end) <= now) continue;
    if (children && !forChildren(o)) continue;
    if (km && o.km > km) continue;
    if (kinds?.length && !kinds.includes(o.kind)) continue;
    if (products?.length && (o.kind !== "market" || !products.some((p) => o.products?.includes(p)))) continue;
    let shown = dayOf(Date.parse(o.start), zone);
    const today = dayOf(now, zone);
    // Begun on another day and still on: told today
    if (shown < today) shown = today;
    if (only && !only.includes(shown)) continue;
    if (!days.has(shown)) days.set(shown, []);
    days.get(shown).push(o);
  }
  for (const list of days.values()) list.sort((a, b) => a.long_run - b.long_run || Date.parse(a.start) - Date.parse(b.start) || a.km - b.km);
  return [...days].sort(([a], [b]) => a.localeCompare(b));
};
// The types of outings, in the order the cards name them.
export const KINDS = ["market", "workshop", "reading", "music", "show", "cinema", "exhibition", "sport", "nature", "visit", "talk", "party", "other"];
// Food-market product filters, in display order.
export const MARKET_PRODUCTS = ["vegetables", "fruits", "cheese", "bread", "meat", "fish", "honey", "wine", "flowers", "bakery"];
// The distances the pill goes through: the one of the integration, then shorter ones.
export const distancesOf = (radius) => [radius, ...[20, 10, 5, 2].filter((d) => d < radius)].slice(0, 4);
