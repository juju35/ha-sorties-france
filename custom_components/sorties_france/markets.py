"""Recurring food markets from OpenStreetMap (Overpass API), complementing OpenAgenda."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import unicodedata
from collections.abc import Iterable
from datetime import datetime, time, timedelta, tzinfo
from typing import Any
from urllib.parse import quote

import aiohttp

from .api import MAX_JSON, PLACE_DECIMALS, PLACE_MARGIN
from .const import LONG_RUN_DAYS, VERSION
from .outings import ANYTHING, Outing, Taste, distance, products_of

_LOGGER = logging.getLogger(__name__)

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
OVERPASS_TIMEOUT = aiohttp.ClientTimeout(total=20)
OVERPASS_HEADERS = {"User-Agent": f"ha-sorties-france/{VERSION} (+https://github.com/juju35/ha-sorties-france)"}
GEO_API_URL = "https://geo.api.gouv.fr/communes"
GEO_TIMEOUT = aiohttp.ClientTimeout(total=5)
MAX_OVERPASS_KM = 40
MAX_MARKETS = 100
_GENERIC_MARKET_RE = re.compile(
    r"^(?:marches?|halles?)(?:\s+(?:alimentaires?|municipa(?:l|ux)|hebdomadaires?|de plein vent"
    r"|loca(?:l|ux)|bio(?:logiques?)?|de producteurs|des producteurs|fermiers?|couverts?|nocturnes?"
    r"|de quartier|manufactures?|artisana(?:l|ux)|et|de|produits))*$"
)

_DAYS = {"mo": 0, "tu": 1, "we": 2, "th": 3, "fr": 4, "sa": 5, "su": 6}
_DAY_RE = r"(?:Mo|Tu|We|Th|Fr|Sa|Su)"
_RULE_RE = re.compile(
    rf"^(?P<days>{_DAY_RE}(?:\s*[-,]\s*{_DAY_RE})*)\s+(?P<ranges>\d{{1,2}}:\d{{2}}\s*-\s*\d{{1,2}}:\d{{2}}(?:\s*,\s*\d{{1,2}}:\d{{2}}\s*-\s*\d{{1,2}}:\d{{2}})*)$",
    re.IGNORECASE,
)


def _expand_days(expr: str) -> list[int]:
    days: list[int] = []
    for raw_part in expr.split(","):
        part = raw_part.strip().lower()
        if "-" in part:
            bounds = [p.strip() for p in part.split("-", maxsplit=1)]
            if len(bounds) != 2 or bounds[0] not in _DAYS or bounds[1] not in _DAYS:
                continue
            start_d, end_d = _DAYS[bounds[0]], _DAYS[bounds[1]]
            cur = start_d
            for _ in range(7):
                if cur not in days:
                    days.append(cur)
                if cur == end_d:
                    break
                cur = (cur + 1) % 7
        elif part in _DAYS and _DAYS[part] not in days:
            days.append(_DAYS[part])
    return days


def _parse_time(value: str) -> time | None:
    hour_s, minute_s = value.strip().split(":", maxsplit=1)
    hour, minute = int(hour_s), int(minute_s)
    if hour == 24 and minute == 0:
        return time(23, 59)
    if 0 <= hour <= 23 and 0 <= minute <= 59:
        return time(hour, minute)
    return None


def parse_opening_hours(raw: str) -> list[tuple[int, time, time]]:
    """Parse weekly OSM opening_hours rules (e.g. 'Su 06:00-13:00; We,Sa 08:00-12:30')."""
    slots: list[tuple[int, time, time]] = []
    for chunk in str(raw or "").split(";"):
        match = _RULE_RE.match(chunk.strip())
        if not match:
            continue
        weekdays = _expand_days(match.group("days"))
        for span in match.group("ranges").split(","):
            start_s, end_s = span.split("-", maxsplit=1)
            begin, over = _parse_time(start_s), _parse_time(end_s)
            if begin is None or over is None or over <= begin:
                continue
            for weekday in weekdays:
                pair = (weekday, begin, over)
                if pair not in slots:
                    slots.append(pair)
    return slots


def _coords(element: dict[str, Any]) -> tuple[float, float] | None:
    lat = element.get("lat")
    lon = element.get("lon")
    if lat is None or lon is None:
        center = element.get("center") or {}
        lat, lon = center.get("lat"), center.get("lon")
    try:
        return float(lat), float(lon)
    except (TypeError, ValueError):
        return None


def _norm(text: str) -> str:
    folded = unicodedata.normalize("NFD", unicodedata.normalize("NFC", text).casefold())
    return re.sub(r"\s+", " ", "".join(c for c in folded if not unicodedata.combining(c))).strip()


def _is_generic_market_name(title: str) -> bool:
    return bool(_GENERIC_MARKET_RE.match(_norm(title)))


def _market_url(tags: dict[str, Any], coords: tuple[float, float]) -> str:
    """Return an official HTTPS link when listed, else a standard navigation link to the market."""
    for key in ("website", "contact:website", "contact:facebook"):
        candidate = str(tags.get(key) or "").strip()
        if candidate.startswith("https://"):
            return candidate
    wiki = str(tags.get("wikipedia") or "").strip()
    if ":" in wiki:
        lang, page = wiki.split(":", maxsplit=1)
        lang, page = lang.strip().lower(), page.strip().replace(" ", "_")
        if re.fullmatch(r"[a-z]{2,3}(?:-[a-z]+)?", lang) and page:
            return f"https://{lang}.wikipedia.org/wiki/{quote(page)}"
    lat, lon = coords
    return f"https://www.google.com/maps/dir/?api=1&destination={lat:.5f},{lon:.5f}"


def osm_markets(
    elements: Iterable[dict[str, Any]],
    home: tuple[float, float],
    radius: float,
    start: datetime,
    end: datetime,
    zone: tzinfo,
    taste: Taste = ANYTHING,
) -> list[Outing]:
    """Turn Overpass marketplace elements into dated Outing entries within [start, end]."""
    first_day = start.astimezone(zone).date()
    last_day = end.astimezone(zone).date()
    outings: dict[str, Outing] = {}
    for el in elements:
        tags = el.get("tags")
        if not isinstance(tags, dict):
            continue
        coords = _coords(el)
        if coords is None:
            continue
        km = distance(*home, *coords)
        if km > radius:
            continue
        slots = parse_opening_hours(str(tags.get("opening_hours") or ""))
        if not slots:
            continue
        raw_street = str(tags.get("addr:street") or "").strip()
        housenumber = str(tags.get("addr:housenumber") or "").strip()
        street = " ".join(part for part in (housenumber, raw_street) if part)
        city = str(tags.get("addr:city") or "").strip()
        postcode = str(tags.get("addr:postcode") or "").strip()
        title = str(tags.get("name:fr") or tags.get("name") or (f"Marché — {street}" if street else "Marché")).strip()
        if city and _is_generic_market_name(title) and _norm(city) not in _norm(title):
            title = f"{title} — {city}"
        payments = [
            label
            for tag, label in (
                ("payment:cash", "espèces"),
                ("payment:credit_cards", "CB"),
                ("payment:debit_cards", "carte bancaire"),
            )
            if tags.get(tag) == "yes"
        ]
        wheelchair = {"yes": "Accessible PMR", "limited": "Accès PMR limité"}.get(str(tags.get("wheelchair") or ""), "")
        phone = str(tags.get("phone") or tags.get("contact:phone") or "").strip()
        about_parts = [
            str(tags.get("description:fr") or tags.get("description") or "").strip(),
            f"Organisateur : {tags['operator']}" if tags.get("operator") else "",
            "Produits bio" if tags.get("organic") in {"only", "yes"} else "",
            wheelchair,
            f"Paiement : {', '.join(dict.fromkeys(payments))}" if payments else "",
            f"Tél. : {phone}" if phone else "",
        ]
        about = " · ".join(part for part in about_parts if part)
        conditions_parts = [
            f"Aussi connu sous : {tags['alt_name']}" if tags.get("alt_name") else "",
            f"Horaires habituels : {tags['opening_hours']}" if tags.get("opening_hours") else "",
            "Source : OpenStreetMap",
        ]
        conditions = " · ".join(part for part in conditions_parts if part)
        keywords = " ".join(str(tags.get(k) or "") for k in ("produce", "product", "vending", "market")).strip()
        if not taste.wants("market", title, keywords, about):
            continue
        products = products_of("market", title, keywords, about)
        el_type = str(el.get("type") or "node")
        el_id = str(el.get("id") or "")
        if not el_id:
            continue
        place = f"{street}, {city}" if street and city else (street or city)
        address = ", ".join(part for part in (street, " ".join(p for p in (postcode, city) if p)) if part) or place
        url = _market_url(tags, coords)
        long_run = len({slot_day for slot_day, _, _ in slots}) > LONG_RUN_DAYS
        day = first_day
        while day <= last_day:
            weekday = day.weekday()
            for slot_day, begin_t, end_t in slots:
                if slot_day != weekday:
                    continue
                begin = datetime.combine(day, begin_t, tzinfo=zone)
                over = datetime.combine(day, end_t, tzinfo=zone)
                if over <= start or begin >= end:
                    continue
                outing = Outing(
                    uid=f"osm-{el_type}-{el_id}",
                    title=title,
                    kind="market",
                    start=begin,
                    end=over,
                    place=place,
                    address=address,
                    km=km,
                    age_min=None,
                    age_max=None,
                    about=about,
                    conditions=conditions,
                    url=url,
                    full=False,
                    long_run=long_run,
                    products=products,
                    producers=(),
                )
                outings.setdefault(outing.id, outing)
            day += timedelta(days=1)
    return sorted(outings.values(), key=lambda o: (o.start, o.km))


def merge_outings(open_agenda: list[Outing], markets: list[Outing]) -> list[Outing]:
    """Combine OpenAgenda outings with OSM markets, avoiding same-day duplicates within 1 km."""
    existing_markets = [o for o in open_agenda if o.kind == "market"]
    merged = list(open_agenda)
    for market in markets:
        day = market.start.date()
        dup = any(
            other.start.date() == day
            and abs(other.km - market.km) < 1.0
            and other.title.casefold() == market.title.casefold()
            for other in existing_markets
        )
        if not dup:
            merged.append(market)
    return sorted(merged, key=lambda o: (o.start, o.long_run, o.km))


async def async_fetch_markets(
    session: aiohttp.ClientSession,
    latitude: float,
    longitude: float,
    radius: float,
    url: str = OVERPASS_URL,
) -> list[dict[str, Any]]:
    """Fetch recurring marketplaces around a rounded coordinate from Overpass (best effort)."""
    lat = round(latitude, PLACE_DECIMALS)
    lon = round(longitude, PLACE_DECIMALS)
    radius_m = int((min(radius, MAX_OVERPASS_KM) + PLACE_MARGIN) * 1000)
    query = (
        '[out:json][timeout:15];nwr["amenity"="marketplace"]["opening_hours"]'
        f"(around:{radius_m},{lat},{lon});out center {MAX_MARKETS};"
    )
    try:
        async with session.post(
            url, data={"data": query}, headers=OVERPASS_HEADERS, timeout=OVERPASS_TIMEOUT
        ) as answer:
            if answer.status != 200:
                _LOGGER.warning("Overpass returned HTTP %s", answer.status)
                return []
            body = bytearray()
            async for chunk in answer.content.iter_chunked(65536):
                body += chunk
                if len(body) > MAX_JSON:
                    _LOGGER.warning("Overpass answer exceeded MAX_JSON")
                    return []
        data = json.loads(body)
    except (TimeoutError, aiohttp.ClientError, OSError, ValueError) as err:
        _LOGGER.warning("Overpass markets unavailable: %s", type(err).__name__)
        return []
    elements = data.get("elements") if isinstance(data, dict) else None
    return [el for el in elements if isinstance(el, dict)] if isinstance(elements, list) else []


async def _lookup_commune(
    session: aiohttp.ClientSession,
    lat: float,
    lon: float,
    cache: dict[tuple[float, float], tuple[str, str]],
    sem: asyncio.Semaphore,
    url: str = GEO_API_URL,
) -> tuple[str, str]:
    key = (round(lat, 4), round(lon, 4))
    if key in cache:
        return cache[key]
    async with sem:
        try:
            params = {"lat": str(lat), "lon": str(lon), "fields": "nom,codesPostaux"}
            async with session.get(url, params=params, headers=OVERPASS_HEADERS, timeout=GEO_TIMEOUT) as answer:
                if answer.status != 200:
                    return ("", "")
                data = await answer.json()
        except (TimeoutError, aiohttp.ClientError, OSError, ValueError) as err:
            _LOGGER.debug("Commune lookup unavailable: %s", type(err).__name__)
            return ("", "")
    if isinstance(data, list) and data and isinstance(data[0], dict):
        name = str(data[0].get("nom") or "").strip()
        postcodes = data[0].get("codesPostaux")
        postcode = str(postcodes[0]) if isinstance(postcodes, list) and postcodes else ""
        if name:
            cache[key] = (name, postcode)
            return cache[key]
    return ("", "")


async def async_fill_cities(
    session: aiohttp.ClientSession,
    elements: list[dict[str, Any]],
    cache: dict[tuple[float, float], tuple[str, str]] | None = None,
    url: str = GEO_API_URL,
) -> list[dict[str, Any]]:
    """Fill missing addr:city/addr:postcode on OSM markets using geo.api.gouv.fr (cached, best effort)."""
    shared = cache if cache is not None else {}
    sem = asyncio.Semaphore(5)

    async def _enrich(el: dict[str, Any]) -> dict[str, Any]:
        tags = el.get("tags")
        if not isinstance(tags, dict) or tags.get("addr:city"):
            return el
        coords = _coords(el)
        if coords is None:
            return el
        city, postcode = await _lookup_commune(session, *coords, shared, sem, url)
        if not city:
            return el
        updated = {**tags, "addr:city": city}
        if postcode and not updated.get("addr:postcode"):
            updated["addr:postcode"] = postcode
        return {**el, "tags": updated}

    return list(await asyncio.gather(*(_enrich(el) for el in elements)))
