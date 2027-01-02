# ha-sorties-france

<!-- ha-marketplace:exclude-start -->
[![Marketplace](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg)](https://www.home-assistant.io/integrations/marketplace/)
[![HACS Validation](https://github.com/juju35/ha-sorties-france/actions/workflows/hacs.yml/badge.svg)](https://github.com/juju35/ha-sorties-france/actions/workflows/hacs.yml)
[![Validate](https://github.com/juju35/ha-sorties-france/actions/workflows/validate.yml/badge.svg)](https://github.com/juju35/ha-sorties-france/actions/workflows/validate.yml)
[![Lint](https://github.com/juju35/ha-sorties-france/actions/workflows/lint.yml/badge.svg)](https://github.com/juju35/ha-sorties-france/actions/workflows/lint.yml)
[![Release](https://img.shields.io/github/v/release/juju35/ha-sorties-france)](https://github.com/juju35/ha-sorties-france/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/juju35/ha-sorties-france/blob/main/LICENSE)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/julienstep9)
<!-- ha-marketplace:exclude-end -->

<p align="center"><img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/custom_components/sorties_france/brand/icon.png" alt="Sorties France" width="120"></p>

<p align="center">💛 <b>Free and open source.</b> Support my work with a coffee or a <a href="https://github.com/juju35/ha-sorties-france">star on GitHub ⭐</a><br>
<a href="https://buymeacoffee.com/julienstep9"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="36"></a></p>

Home Assistant integration that answers **"what shall we do this weekend?"** in France: the public events around home, read from the open data of [OpenAgenda](https://openagenda.com), as a **calendar** and with Lovelace cards included. Day by day, with the hour, the place, the distance and the ages, and a button that writes an outing in **your own calendar**.

[![Open your Home Assistant instance and open a repository inside the Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=juju35&repository=ha-sorties-france&category=integration)

| Card | Type | What it shows |
|---|---|---|
| [Sorties](#card) | `custom:sorties-card` | The outings of the weekend or of the coming days, day by day, with filters |
| [Sorties mini](#mini-card) | `custom:sorties-mini-card` | The next outing on one line, with a zoom to the full card |

| This weekend | An outing |
|---|---|
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/card-dark.png"><img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/card.png" alt="The outings of the weekend" width="400"></picture> | <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/card-detail-dark.png"><img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/card-detail.png" alt="The details of an outing" width="400"></picture> |

## Features

- **Day by day**: the hour, the place, the distance and the ages of each outing; a column per day on a wide card
- **Your interests**: choose the types of outings you like, and interests from a list or in your own words; the rest is left out of the calendar, the sensors and the cards
- **Filters** at a tap: this weekend, for children, types of outings, market products, how far
- **Market producers**: filter recurring food markets by product and see expected producers when organisers list them
- **Add to your calendar** in one tap, a tick showing what is already in it
- **The details** of an outing: what it is about, the conditions, its page on OpenAgenda
- **A calendar of Home Assistant**: the outings also show in its calendar page, in the calendar cards and in your automations
- The exhibitions and other long events come last in their day and stay out of the calendar, which they would fill
- **Sensors**: how many outings today and this weekend
- `custom:sorties-card` and `custom:sorties-mini-card`, **shipped with the integration** and loaded automatically, with a visual editor
- **Illustrated header**: a village square with its bandstand, its market and the date of the next outing on the notice board; night with a dark theme
- **No account, no key**. Several places can be followed
- English, French, German, Spanish, Serbian (Cyrillic and Latin), Italian, Dutch, Portuguese, Polish, Romanian, Danish, Swedish, Bulgarian, Russian, Ukrainian, Hungarian, Slovak, Czech, Slovenian, Latvian and Greek

> [!NOTE]
> Only the events whose organiser publishes them on OpenAgenda are there: some towns publish everything, others nothing. Check the page of an event before you leave.

## Prerequisites

- Home Assistant 2025.8 or later
- A place in France, overseas included
- An Internet connection: the data is read every 6 hours

<!-- ha-marketplace:exclude-start -->
## Installation

### Via the Marketplace (recommended)

Click the button below to add the repository directly:

[![Add to the Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=juju35&repository=ha-sorties-france&category=integration)

Then click **Install** and restart Home Assistant.

Or manually:

1. Open **Settings → Marketplace → Add from link** (top right; this needs a GitHub account connected)
2. Add `https://github.com/juju35/ha-sorties-france` — Type: **Integration**
3. Open **Sorties France** and click **Install**
4. Restart Home Assistant

The cards are **part of the integration**: at startup they are added to the dashboard resources (`/sorties_france_static/sorties-card.js`, module). After an install or an update, restart Home Assistant and refresh the browser (clear the companion app cache if needed).

If your dashboards are in YAML mode, the cards are loaded on every page without going through the resources.

### Manual

1. Download `sorties_france.zip` from the [latest release](https://github.com/juju35/ha-sorties-france/releases/latest) (the repository alone does not hold the built cards)
2. Unzip it into `/config/custom_components/sorties_france/`
3. Restart Home Assistant
<!-- ha-marketplace:exclude-end -->

## Configuration

### Integration

[![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=sorties_france)

1. **Settings → Devices & services → Add integration → Sorties France**: a name and a place, your home by default.
2. **Configure**: how far to look (20 km by default, up to 60), how many days ahead (14 by default, up to 60), and the **calendar to add to**. Without one, the cards have no button to add an outing.
3. **Types** and **Interests**, in the same options: an outing of a chosen type, *or* with the words of an interest in its title, keywords or description, is kept. Nothing chosen: everything is. The interests are in French, as the events are; type your own words if one is missing (*accordéon*, *Lego*…).
4. **Reconfigure** changes the place.

The place is sent **rounded to about a kilometre** to `public.opendatasoft.com`, which hosts the open data, over HTTPS. Nothing else is sent, and to nobody else.

### Card

Add the **Sorties** card from the card picker: every option is in the visual editor. In YAML:

```yaml
type: custom:sorties-card
```

```yaml
type: custom:sorties-mini-card
```

Every option, at its default:

```yaml
type: custom:sorties-card
title: Outings
weekend: true
children: false
kinds: []
show_filters: true
show_title: true
show_subtitle: true
illustration: true
illustration_theme: auto
```

| Option | Type | Default | Description |
|---|---|---|---|
| `place` | string | the first one | Both: the calendar of the place to show, when several are followed |
| `title` | string | Outings (translated) | Both: title of the card |
| `weekend` | boolean | `true` | Both: this weekend only, until the filter is tapped |
| `children` | boolean | `false` | Both: for children only, until the filter is tapped |
| `kinds` | list | all | Both: these types only, until the filter is tapped: `market`, `workshop`, `reading`, `music`, `show`, `cinema`, `exhibition`, `sport`, `nature`, `visit`, `talk`, `party`, `other` |
| `distance` | number | the one of the integration | Both: no further than this, in kilometres, until the filter is tapped |
| `show_filters` | boolean | `true` | Both: the filters |
| `show_title` | boolean | `true` | Both: show the title |
| `show_subtitle` | boolean | `true` | Both: the line under the title |
| `illustration` | boolean | `true` | Both: the illustrated header |
| `animations` | boolean | `true` | Both: the animations and the transitions: `false` stops everything that moves in this card, as the reduced motion setting of the system does for all of them |
| `illustration_theme` | string | `auto` | Both: `auto` (Home Assistant's theme), `day` or `night` |
| `zoom` | boolean | `true` | Mini card: the detail button |
| `language` | string | Home Assistant's | Both: force a language of the card |

### Entities

The names below are for a place called *Sorties*, in English; the ids follow the language of Home Assistant.

| Entity | What it gives |
|---|---|
| `calendar.sorties_outings` | The outings, without the exhibitions |
| `sensor.sorties_outings_today` | How many are left today |
| `sensor.sorties_outings_this_weekend` | How many are left this weekend |

### Action

`sorties_france.add_to_calendar` writes an outing in a calendar, the one of the options unless told. `event` is the `uid` the calendar of the outings gives. An outing already added is not added twice; delete its event from the calendar and it can be added again, within the hour.

```yaml
automation:
  - alias: The outings of the weekend, on Friday evening
    triggers:
      - trigger: time
        at: "18:00:00"
    conditions:
      - condition: time
        weekday: fri
      - condition: numeric_state
        entity_id: sensor.sorties_outings_this_weekend
        above: 0
    actions:
      - action: notify.mobile_app_phone
        data:
          title: This weekend
          message: "{{ states('sensor.sorties_outings_this_weekend') }} outings around home"
```

### Diagnostics

**Settings → Devices & services → Sorties France → ⋮ → Download diagnostics** gives the settings and the counts. The coordinates, the outings and the calendar are left out: the file can be attached to an issue.

## Screenshots

### Animations

A 6-second loop. With `prefers-reduced-motion`, everything stays still.

| Light | Dark |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/banner.gif" alt="header animation" width="400"> | <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/banner-dark.gif" alt="header animation, dark theme" width="400"> |

### Card

| Light | Dark |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/card.png" alt="the card" width="400"> | <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/card-dark.png" alt="the card, dark theme" width="400"> |

On a wide card, a column per day:

| Light | Dark |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/card-wide.png" alt="a wide card" width="400"> | <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/card-wide-dark.png" alt="a wide card, dark theme" width="400"> |

The coming days, the exhibitions last in their day:

| Light | Dark |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/card-days.png" alt="the coming days" width="400"> | <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/card-days-dark.png" alt="the coming days, dark theme" width="400"> |

The details of an outing:

| Light | Dark |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/card-detail.png" alt="the details of an outing" width="400"> | <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/card-detail-dark.png" alt="the details of an outing, dark theme" width="400"> |

The types of outings, two of them chosen:

| Light | Dark |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/card-types.png" alt="the types of outings" width="400"> | <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/card-types-dark.png" alt="the types of outings, dark theme" width="400"> |

Food-market products filter and expected producers:

| Light | Dark |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/card-products.png" alt="market products and producers" width="400"> | <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/card-products-dark.png" alt="market products and producers, dark theme" width="400"> |

Details of a food market (products, expected producers, hours and link):

| Light | Dark |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/card-market.png" alt="market details" width="400"> | <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/card-market-dark.png" alt="market details, dark theme" width="400"> |

Classic header (`illustration: false`), for children:

| Light | Dark |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/card-classic.png" alt="classic header" width="400"> | <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/card-classic-dark.png" alt="classic header, dark theme" width="400"> |

### Mini card

| Light | Dark |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/mini-card.png" alt="mini card" width="380"> | <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/mini-card-dark.png" alt="mini card, dark theme" width="380"> |

Unfolded with its detail button (top right; click it again or anywhere outside the card to go back):

| Light | Dark |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/mini-card-zoom.png" alt="mini card unfolded" width="380"> | <img src="https://raw.githubusercontent.com/juju35/ha-sorties-france/main/screenshots/mini-card-zoom-dark.png" alt="mini card unfolded, dark theme" width="380"> |

## How it works

- **For children** keeps the outings whose age is given and under 13. An outing without an age says nothing about it and is left out of this filter.
- **Type** (market, show, workshop, music…): OpenAgenda has none, it is guessed from the words of the title, then of the keywords and the description. *Other* holds what no word tells.
- **Recurring food markets**: complemented from OpenStreetMap (`amenity=marketplace` with `opening_hours` via Overpass API, rounded to about a kilometre) when OpenAgenda does not list them; best-effort so OpenAgenda outings still load if Overpass is unreachable.
- An event on more than 3 days of the same week is taken for an exhibition; a market every Saturday is not.
- Around a big city with more than 1,500 events, they are read within a shorter distance, the one the card then tells.
- The card shows the next 14 days with an outing. Where there are more than 1,000 outings, each day keeps the nearest ones.
- When the open data does not answer, what was known stays for two days; it is asked again after 30 minutes, then less and less often.

To debug:

```yaml
logger:
  default: warning
  logs:
    custom_components.sorties_france: debug
```

## Development

The cards' source is split into ES modules under `src/sorties-card/` (entry `src/sorties-card/index.js`). `npm run build` assembles them into `custom_components/sorties_france/frontend/sorties-card.js`, which is not committed: build it before the tests, the screenshots and the release (modules share one scope once assembled, so top-level names stay unique; a new module must be listed in `index.js`).

```bash
npm ci && npm run build
pip install -r requirements_test.txt && pytest
node --test test/*.test.mjs
npm run screenshots   # the stills and the GIFs, light and dark (needs ffmpeg), into screenshots/
```

Python tests live in `tests/` (pytest); the cards' JavaScript tests live in `test/`. The screenshots are rendered by the **Screenshots** workflow on each pull request and committed to its branch by the screenshots bot.

### Releasing

1. Bump the version in `custom_components/sorties_france/manifest.json`, `VERSION` in `custom_components/sorties_france/const.py` and `SORTIES_CARD_VERSION` in `src/sorties-card/core.js`
2. Add a `## <version> - <date>` section at the top of [CHANGELOG.md](https://github.com/juju35/ha-sorties-france/blob/main/CHANGELOG.md)
3. Merge to `main`, then run the **Release** workflow by hand (`gh workflow run release.yml`)

## Translations

The integration and its cards follow the language of Home Assistant. Currently supported:

| Language | Code |
|---|---|
| Français | `fr` |
| English | `en` |
| Deutsch | `de` |
| Español | `es` |
| Српски (Serbian, Cyrillic) | `sr` |
| Srpski (Serbian, Latin) | `sr-Latn` |
| Italiano | `it` |
| Nederlands | `nl` |
| Português (Portugal) | `pt` |
| Polski | `pl` |
| Română | `ro` |
| Dansk | `da` |
| Svenska | `sv` |
| Български | `bg` |
| Русский | `ru` |
| Українська | `uk` |
| Magyar | `hu` |
| Slovenčina | `sk` |
| Čeština | `cs` |
| Slovenščina | `sl` |
| Latviešu | `lv` |
| Ελληνικά | `el` |

Brazilian Portuguese (`pt-BR`): the integration has its own texts; the cards use the European Portuguese ones.

Contributions for additional languages are welcome!

## License

[MIT](https://github.com/juju35/ha-sorties-france/blob/main/LICENSE)

## Support

If you find this project useful, you can support its development:

<a href="https://buymeacoffee.com/julienstep9"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="50"></a>
