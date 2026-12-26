// ---------------------------------------------------------------------------
// The mini card: the header alone, with the next outing; its detail button unfolds the full card
// ---------------------------------------------------------------------------
import { SortiesCard } from "./full-card.js";
import { dayOf, plusDays } from "./outing-data.js";

export class SortiesMiniCard extends SortiesCard {
  static get mini() {
    return true;
  }

  static getConfigElement() {
    return document.createElement("sorties-mini-card-editor");
  }

  _miniLine() {
    return "";
  }

  // The next outing: when in the pill, what under the title.
  _pillText() {
    const { gone, waiting, next, today } = this._data;
    if (!this._isFolded() || gone || waiting) return super._pillText();
    if (!next) return this._t("none");
    const start = Date.parse(next.start);
    const day = dayOf(start, this._zone());
    if (day <= today) return `${this._t("today")}, ${start < this._now() ? this._when(next) : this._hour(start)}`;
    return `${day === plusDays(today, 1) ? this._t("tomorrow") : this._date(start, { weekday: "short", day: "numeric" })}, ${this._hour(start)}`;
  }

  _statsText() {
    const { gone, next } = this._data;
    return this._isFolded() && next && !gone ? [next.title] : super._statsText();
  }

  _level() {
    const { gone, waiting, next } = this._data;
    return !this._isFolded() ? super._level() : gone || waiting || !next ? "na" : "sleep";
  }
}
