# Changelog

## 1.3.4 - 2027-01-02

### Fixes
- **Always show Directions on OSM markets**: every OpenStreetMap market now links directly to Google Maps directions (**Itinéraire** with `mdi:directions`) instead of showing **Event page** for website or Wikipedia links.

## 1.3.3 - 2027-01-02

### Fixes
- **Directions button**: use a Google Maps directions link (`https://www.google.com/maps/dir/?api=1&destination=lat,lon`) when a market has no official page, labeled **Directions** (`Itinéraire` in French, all 22 languages) instead of **Event page**. Works on desktop and mobile.

## 1.3.2 - 2027-01-02

### Fixes
- **Market commune names**: when an OpenStreetMap market has a generic name (*Marché alimentaire*, *Marché municipal*, *Marché*…) and no `addr:city` tag, resolve its commune from `geo.api.gouv.fr` (cached, parallel, public market coordinates only) and display it in the title (`Marché alimentaire — Mordelles`) and place line.
- **Standard market links**: use `website`, `contact:website`, `contact:facebook` or Wikipedia links (`https://`) when listed; otherwise fall back to a standard `geo:` navigation link (RFC 5870, opens the device's default navigation app) instead of `openstreetmap.org` or Google Maps.

## 1.3.1 - 2027-01-02

### Fixes
- **OpenStreetMap markets**: send an explicit `User-Agent` header to Overpass (Overpass rejects the default `HomeAssistant/… aiohttp/…` header with HTTP 406), log Overpass errors as warnings instead of debug, and avoid repeating the market title as its place when no street or city tag is present.

## 1.3.0 - 2027-01-02

### Features
- **Recurring food markets from OpenStreetMap**: complements OpenAgenda with weekly marketplaces from the public Overpass API (`amenity=marketplace` with `opening_hours`), so recurring food markets appear on the calendar and the card all over France (no account, no API key).

### Fixes
- **Market classification**: guided walks at *Halles en Commun* are no longer classified as food markets.

## 1.2.0 - 2027-01-02

### Features
- **Market producers**: filter food markets by product (vegetables, fruits, cheese, bread, meat, fish, honey, wine, flowers, bakery) using words from organiser listings, and show expected producers on each market date and detail dialog whenever organisers list them. Nothing is invented when organisers omit producers or products.

## 1.1.0 - 2027-01-01

### Features
- **`animations: false`**: stops everything that moves in one card, its animations and its transitions, and keeps its states and its buttons. In YAML and in the visual editor, for the full card and the mini card. Nothing changes without it, and the reduced motion setting of the system still stops them everywhere.

### Fixes
- **Integration icon**: it has the same margin as the icons of the other integrations.

### Performance
- The JavaScript files of the release are minified: they are about a quarter smaller, so dashboards download and read them faster. Nothing else changes.
- The card shows faster the first time after an update, away from home above all: Home Assistant now sends the files of the integration compressed, 30 KB instead of 110 KB

## 1.0.1 - 2026-12-27

### Fixes

- With the classic header (`illustration: false`), the page no longer moves up every minute when it is scrolled to its end

### Performance

- The cards are no longer drawn again when the outings received have not changed

## 1.0.0 - 2026-12-26

### Features

- First version: the public events around a place in France, from the open data of OpenAgenda, without any account
- A calendar entity with the outings, and sensors for how many are left today and this weekend
- `custom:sorties-card` and `custom:sorties-mini-card`, shipped with the integration: day by day, with filters for the weekend, children, the types and the distance
- Types of outings and interests to choose, from a list or in your own words
- A button and an action that add an outing to one of your calendars
- Illustrated header: a village square with the date of the next outing on its notice board, by day and by night
