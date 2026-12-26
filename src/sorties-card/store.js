// ---------------------------------------------------------------------------
// The cards on the page, redrawn once their language is in (scripts/i18n-split.mjs), and the outings of each place
// ---------------------------------------------------------------------------
export const store = { cards: new Set(), places: new Map() };

// The outings of a place, followed once for all the cards that show it. What was received stays when no card shows it any
// more: Home Assistant builds the cards again at every change of view, and a card filled late would move the page.
export const follow = (hass, id, listener) => {
  let place = store.places.get(id);
  if (!place) {
    place = { data: null, error: false, listeners: new Set(), stop: null };
    store.places.set(id, place);
  }
  place.listeners.add(listener);
  if (!place.stop && hass.connection?.subscribeMessage) {
    const receive = (data) => {
      place.data = data;
      place.error = false;
      for (const fn of [...place.listeners]) fn();
    };
    const wait = hass.connection.subscribeMessage(receive, { type: "sorties_france/subscribe", entity_id: id });
    const stop = () => wait.then((off) => off()).catch(() => {});
    place.stop = stop;
    wait.catch(() => {
      if (place.stop !== stop) return;
      place.stop = null;
      place.error = true;
      for (const fn of [...place.listeners]) fn();
    });
  }
  return () => {
    place.listeners.delete(listener);
    if (place.listeners.size) return;
    place.stop?.();
    place.stop = null;
  };
};
