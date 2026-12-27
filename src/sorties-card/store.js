// ---------------------------------------------------------------------------
// The cards on the page, redrawn once their language is in (scripts/i18n-split.mjs), and the outings of each place
// ---------------------------------------------------------------------------
export const store = { cards: new Set(), places: new Map() };

// After a refusal (Home Assistant still starting), asked again: soon, then every minute.
const RETRY = [5000, 10000, 30000, 60000];

const tell = (place) => {
  for (const fn of [...place.listeners]) fn();
};

// Subscribes to a place, again until it is taken, and at each new connection (`resubscribe: false`: Home Assistant's own
// attempt after a restart is made once, often before the integration is there).
const start = (place, id, connection) => {
  const receive = (data) => {
    if (place.stop !== stop) return;
    // The same outings come again at every change of view: nothing to draw.
    const same = !place.error && JSON.stringify(data) === JSON.stringify(place.data);
    place.data = data;
    place.error = false;
    place.tries = 0;
    if (!same) tell(place);
  };
  let wait;
  let timer;
  const again = () => {
    if (place.stop !== stop) return;
    clearTimeout(timer);
    start(place, id, connection);
  };
  const ready = () => {
    // The old connection took the subscription with it
    wait = null;
    connection.removeEventListener?.("ready", ready);
    again();
  };
  const stop = () => {
    clearTimeout(timer);
    connection.removeEventListener?.("ready", ready);
    wait?.then((off) => off()).catch(() => {});
  };
  place.stop = stop;
  connection.addEventListener?.("ready", ready);
  wait = connection.subscribeMessage(receive, { type: "sorties_france/subscribe", entity_id: id }, { resubscribe: false });
  wait.catch((err) => {
    if (place.stop !== stop) return;
    connection.removeEventListener?.("ready", ready);
    if (!place.error) {
      place.error = true;
      tell(place);
    }
    // Refused for good: these rights do not change by themselves
    if (err?.code === "unauthorized") return;
    timer = setTimeout(again, RETRY[Math.min(place.tries++, RETRY.length - 1)]);
  });
};

// The outings of a place, followed once for all the cards that show it. What was received stays when no card shows it any
// more: Home Assistant builds the cards again at every change of view, and a card filled late would move the page.
export const follow = (hass, id, listener) => {
  let place = store.places.get(id);
  if (!place) {
    place = { data: null, error: false, tries: 0, listeners: new Set(), stop: null };
    store.places.set(id, place);
  }
  place.listeners.add(listener);
  if (!place.stop && hass.connection?.subscribeMessage) start(place, id, hass.connection);
  return () => {
    place.listeners.delete(listener);
    if (place.listeners.size) return;
    place.stop?.();
    place.stop = null;
    place.tries = 0;
  };
};
