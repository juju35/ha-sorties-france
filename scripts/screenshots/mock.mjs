// A mock Sorties France integration for the screenshots and the tests: an invented village, on a fixed clock (NOW), a
// Saturday morning.
export const NOW = Date.parse("2026-12-26T08:10:00+01:00");
const PLACE = "calendar.outings";

const at = (day, time) => `2026-12-${day}T${time}:00+01:00`;
const outing = (id, title, kind, day, from, to, place, km, ages = [null, null], more = {}) => ({
  id, title, kind, start: at(day, from), end: at(day, to), place, address: `${place}, Saint-Exemple`, km, age_min: ages[0], age_max: ages[1],
  about: "", conditions: "", url: `https://openagenda.com/example/events/${id}`, full: false, long_run: false, ...more,
});
const OUTINGS = [
  outing("market", "Farmers' market", "market", 26, "09:00", "13:00", "Town hall square", 2, [0, 99], {
    products: ["vegetables", "cheese", "bread", "honey"],
    producers: ["Ferme du Moulin", "La Chèvrerie Verte", "Rucher des Pins"],
    about: "Organic products · Wheelchair accessible · Payment: cash, card",
    conditions: "Weekly hours: Sa 09:00-13:00 · Source: OpenStreetMap",
  }),
  outing("tales", "Winter tales at the theatre", "show", 26, "15:00", "16:00", "Village hall", 3, [4, null], {
    about: "A storyteller, a harp and a lantern: five tales from the mountains for the shortest days of the year.",
    conditions: "Free, booking advised.",
  }),
  outing("glass", "Paper stained glass workshop", "workshop", 27, "10:30", "12:00", "Museum", 12, [6, 10]),
  outing("band", "Brass band under the bandstand", "music", 27, "17:00", "18:00", "Castle park", 6, [0, 99]),
];
const MORE = [
  outing("walk", "Birds of the marsh", "nature", 29, "09:30", "11:30", "Marsh car park", 9, [8, null]),
  outing("quiz", "Pub quiz", "party", 29, "20:30", "23:00", "Café of the port", 4, [18, null], { full: true }),
  outing("film", "Short films", "cinema", 30, "18:00", "19:30", "Library", 5),
  ...[26, 27, 28, 29, 30].map((d) => outing(`maps-${d}`, "Old maps", "exhibition", d, "10:00", "18:00", "Museum", 12, [0, 99], { long_run: true })),
];
// A crowded Saturday, to unfold.
const CROWD = Array.from({ length: 8 }, (_, i) => outing(`stage-${i}`, `Stage ${i + 1}`, "music", 26, `1${i}:00`, `1${i}:45`, "Main street", 1 + i / 2));

// What the integration sends. `state`: "ok" (two days of outings), "days" (more days, exhibitions), "crowd", "quiet"
// (nothing), "off" (the open data does not answer), "wait" (nothing received yet).
export const mockData = (state = "ok", { canAdd = true, added = ["tales"] } = {}) => ({
  radius: 20,
  can_add: canAdd,
  added,
  outings: { days: [...OUTINGS, ...MORE], crowd: [...OUTINGS, ...CROWD], quiet: [], off: [] }[state] ?? OUTINGS,
});

export const mockHass = ({ dark = false, state = "ok", calls = [], fail = false, canAdd, added } = {}) => ({
  language: "en",
  locale: { language: "en", number_format: "language", time_format: "12" },
  themes: { darkMode: dark },
  user: { is_admin: true, name: "Admin" },
  config: { components: ["sorties_france"], time_zone: "Europe/Paris" },
  states: { [PLACE]: { entity_id: PLACE, state: state === "off" ? "unavailable" : "off", attributes: {} } },
  entities: { [PLACE]: { entity_id: PLACE, platform: "sorties_france", device_id: "place", translation_key: "outings" } },
  devices: { place: { id: "place", name: "Outings" } },
  calls,
  callService: async (...args) => {
    calls.push(args);
    if (fail) throw { message: "not allowed" };
  },
  connection: {
    subscribed: 0,
    async subscribeMessage(receive) {
      this.subscribed++;
      this.receive = receive;
      if (state !== "wait") receive(mockData(state, { canAdd, added }));
      return () => this.subscribed--;
    },
  },
});
