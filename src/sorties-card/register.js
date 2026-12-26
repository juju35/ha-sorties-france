// ---------------------------------------------------------------------------
// Registration
// ---------------------------------------------------------------------------
import { pickerDefine } from "./card-picker.js";
import { SORTIES_CARD_VERSION } from "./core.js";
import { SortiesCard } from "./full-card.js";
import { SortiesMiniCard } from "./mini-card.js";
import { SortiesCardEditor, SortiesMiniCardEditor } from "./visual-editors.js";

export const define = (name, cls) => {
  if (!customElements.get(name)) pickerDefine(name, cls);
};
define("sorties-card", SortiesCard);
define("sorties-mini-card", SortiesMiniCard);
define("sorties-card-editor", SortiesCardEditor);
define("sorties-mini-card-editor", SortiesMiniCardEditor);

window.customCards = window.customCards || [];
for (const card of [
  {
    type: "sorties-card",
    name: "Sorties Card",
    description: "What is on near home in France, day by day, by age and distance, with a button that adds an outing to your calendar.",
  },
  {
    type: "sorties-mini-card",
    name: "Sorties Mini Card",
    description: "The next outing, with a detail button to the full card.",
  },
]) {
  if (!window.customCards.some((c) => c.type === card.type))
    window.customCards.push({ ...card, preview: true, documentationURL: "https://github.com/juju35/ha-sorties-france" });
}

console.info(
  `%c SORTIES-CARD %c v${SORTIES_CARD_VERSION} `,
  "color: white; background: #7c4ddb; font-weight: 700;",
  "color: #7c4ddb; background: white; font-weight: 700;",
);
