// ---------------------------------------------------------------------------
// The header's scene: a village square on market day, the date of the next outing on its poster board; by night, the windows
// and the garland are lit
// ---------------------------------------------------------------------------
import { esc } from "./helpers.js";
import { SQUARE } from "./scene-art.js";

// What never moves ships as an image set in the style sheet; the clouds, the garland and the date are drawn over it in a
// light inline SVG, without ids: several cards share a page safely. Every animation lasts a divisor of 6 s, so that a 6 s
// recording loops.
export const SCENE_W = 330;

const SKY = { day: "linear-gradient(#9ad3f5, #f3e9d5)", night: "linear-gradient(#111d3a, #4a4770)" };
const paving = (joint, a, b) => `linear-gradient(${joint}, ${joint}) 0 0 / 100% 1.5px no-repeat, repeating-linear-gradient(90deg, ${a} 0 13px, ${joint} 13px 14px, ${b} 14px 25px, ${joint} 25px 26px)`;
const PAVING = { day: paving("#a89a86", "#c9bba4", "#d4c7b2"), night: paving("#3b3e50", "#5a5d70", "#636679") };

const sceneImage = (body) => {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${SCENE_W}" height="80" viewBox="0 0 ${SCENE_W} 80">${body}</svg>`;
  return `url("data:image/svg+xml,${svg.replace(/"/g, "'").replace(/[%#<>]/g, encodeURIComponent)}")`;
};
const sheets = new Map();
// The style rules of the image, set apart from the header: they are long and change only with the night.
export const sceneStyle = (night) => {
  const key = night ? "night" : "day";
  if (!sheets.has(key))
    sheets.set(
      key,
      `  .banner { background: ${SKY[key]}; }
  .scene-art { background: ${sceneImage(SQUARE[key].still)} 0 0 / ${SCENE_W}px 80px no-repeat; }
  .strip { background: ${PAVING[key]}; }`,
    );
  return sheets.get(key);
};

const DATE = 'text-anchor="middle" font-family="Roboto,Arial,sans-serif" font-weight="700"';
/** Behind the square: the moon and the stars, the clouds. */
export const skySvg = (night) => {
  const { back, clouds } = SQUARE[night ? "night" : "day"];
  return `<svg class="scene sky" viewBox="0 0 ${SCENE_W} 80" aria-hidden="true" focusable="false">${back}<g class="clouds">${clouds}</g></svg>`;
};
/** Over it: the garland, and the date (`{ day: "Sat", number: "13" }`) on the board. */
export const sceneSvg = (night, date) => {
  const text = date ? `<text x="135" y="50.3" ${DATE} font-size="6.2" fill="#ffffff">${esc(date.day)}</text><text x="135" y="66" ${DATE} font-size="13.5" fill="#24384f">${esc(date.number)}</text>` : "";
  return `<svg class="scene" viewBox="0 0 ${SCENE_W} 80" aria-hidden="true" focusable="false"><g class="garland">${SQUARE[night ? "night" : "day"].garland}</g>${text}</svg>`;
};
