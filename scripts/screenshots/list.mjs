// Every capture of screenshots/: the stills (stills.mjs) and the GIFs (animations.mjs), each with its dark twin. The
// screenshots test reads it to flag a file of screenshots/ that no script produces any more.
// A light shot and its dark twin, both in English.
const pair = (file, extra = {}) => [
  { file, theme: "light", ...extra },
  { file: `${file}-dark`, theme: "dark", ...extra },
];

export const FULL = 480;
export const MINI = 440;
const WIDE = 900;
export const SHOTS = [
  // This weekend, day by day.
  ...pair("card", { tag: "sorties-card", config: {} }),
  // A wide card: a column per day.
  ...pair("card-wide", { tag: "sorties-card", config: {}, width: WIDE }),
  // The coming days, the exhibitions last in their day.
  ...pair("card-days", { tag: "sorties-card", config: { weekend: false }, hass: { state: "days" }, width: WIDE }),
  // An outing opened.
  ...pair("card-detail", { tag: "sorties-card", config: {}, clicks: ['[data-arg="tales"]'] }),
  // The types to choose from, two of them chosen.
  ...pair("card-types", { tag: "sorties-card", config: { kinds: ["music", "show"] }, clicks: ['[data-action="types"]'] }),
  // Food-market product filter and expected producers.
  ...pair("card-products", { tag: "sorties-card", config: {}, clicks: ['[data-action="products"]', '[data-arg="cheese"]'] }),
  // A food market opened, with its products, producers, hours and source link.
  ...pair("card-market", { tag: "sorties-card", config: {}, clicks: ['[data-arg="market"]'] }),
  // Without the illustration, for children.
  ...pair("card-classic", { tag: "sorties-card", config: { illustration: false, children: true } }),
  // The mini card, then unfolded by its detail button.
  ...pair("mini-card", { tag: "sorties-mini-card", config: {}, width: MINI }),
  ...pair("mini-card-zoom", { tag: "sorties-mini-card", config: {}, clicks: ['[data-action="zoom"]'] }),
];

export const GIFS = [
  // By day the flags sway and the clouds drift; by night the garland glows.
  { name: "banner", tag: "sorties-card", width: 480, banner: true, config: {} },
];
