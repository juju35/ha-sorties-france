"""Recurring food markets from OpenStreetMap (Overpass API)."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, time
from zoneinfo import ZoneInfo

from custom_components.sorties_france.markets import merge_outings, osm_markets, parse_opening_hours
from custom_components.sorties_france.outings import Outing, Taste

ZONE = ZoneInfo("Europe/Paris")
HOME = (48.1173, -1.6778)
START = datetime(2026, 6, 10, 10, 0, tzinfo=ZONE)  # Wednesday
END = datetime(2026, 6, 20, 0, 0, tzinfo=ZONE)


def test_parse_opening_hours():
    assert parse_opening_hours("Su 06:00-13:00") == [(6, time(6, 0), time(13, 0))]
    assert parse_opening_hours("We,Sa 08:00-12:30") == [
        (2, time(8, 0), time(12, 30)),
        (5, time(8, 0), time(12, 30)),
    ]
    assert parse_opening_hours("Tu-Th 15:00-19:00; Sa 08:00-13:00") == [
        (1, time(15, 0), time(19, 0)),
        (2, time(15, 0), time(19, 0)),
        (3, time(15, 0), time(19, 0)),
        (5, time(8, 0), time(13, 0)),
    ]
    assert parse_opening_hours("24/7") == []
    assert parse_opening_hours("invalid") == []


def test_osm_markets_nodes_ways_and_filters():
    elements = [
        {
            "type": "node",
            "id": 101,
            "lat": 48.12,
            "lon": -1.68,
            "tags": {
                "amenity": "marketplace",
                "name": "Marché Villejean",
                "opening_hours": "Fr 07:45-12:45",
                "operator": "Mairie de Rennes",
                "organic": "yes",
                "produce": "légumes, fromages",
            },
        },
        {
            "type": "way",
            "id": 202,
            "center": {"lat": 48.13, "lon": -1.67},
            "tags": {
                "amenity": "marketplace",
                "name": "Marché Hoche",
                "opening_hours": "Th 15:00-20:00",
                "addr:street": "Place Hoche",
                "addr:city": "Rennes",
            },
        },
        {
            "type": "node",
            "id": 303,
            "lat": 49.0,
            "lon": -1.68,
            "tags": {"amenity": "marketplace", "name": "Too far", "opening_hours": "Fr 08:00-12:00"},
        },
        {
            "type": "node",
            "id": 404,
            "lat": 48.12,
            "lon": -1.68,
            "tags": {"amenity": "marketplace", "name": "No hours"},
        },
    ]
    found = osm_markets(elements, HOME, 20, START, END, ZONE)
    assert [(o.title, o.start.day, o.start.hour, o.end.hour) for o in found] == [
        ("Marché Hoche", 11, 15, 20),
        ("Marché Villejean", 12, 7, 12),
        ("Marché Hoche", 18, 15, 20),
        ("Marché Villejean", 19, 7, 12),
    ]
    villejean = next(o for o in found if o.title == "Marché Villejean")
    assert villejean.kind == "market"
    assert villejean.place == ""
    assert villejean.products == ("vegetables", "cheese")
    assert villejean.producers == ()
    assert villejean.url == "https://www.google.com/maps/dir/?api=1&destination=48.12000,-1.68000"
    assert "Mairie de Rennes" in villejean.about and "Produits bio" in villejean.about
    assert "OpenStreetMap" in villejean.conditions
    assert not villejean.long_run
    daily = osm_markets(
        [
            {
                "type": "relation",
                "id": 70007,
                "center": {"lat": 48.11, "lon": -1.68},
                "tags": {
                    "amenity": "marketplace",
                    "name": "La Criée, marché central",
                    "alt_name": "Halles centrales",
                    "opening_hours": "Mo-Fr 09:00-19:00",
                    "website": "https://www.lacriee-marchecentral.com/",
                    "wheelchair": "yes",
                    "payment:cash": "yes",
                    "addr:housenumber": "1",
                    "addr:street": "Rue Jules Simon",
                },
            }
        ],
        HOME,
        20,
        START,
        END,
        ZONE,
    )
    assert daily and daily[0].long_run
    assert daily[0].url == "https://www.google.com/maps/dir/?api=1&destination=48.11000,-1.68000"
    assert daily[0].place == "1 Rue Jules Simon"
    assert "Accessible PMR" in daily[0].about and "espèces" in daily[0].about
    assert "Halles centrales" in daily[0].conditions

    generic = osm_markets(
        [
            {
                "type": "node",
                "id": 909,
                "lat": 48.07,
                "lon": -1.84,
                "tags": {
                    "amenity": "marketplace",
                    "name": "Marché alimentaire",
                    "addr:city": "Mordelles",
                    "opening_hours": "Tu 07:00-13:00",
                },
            }
        ],
        HOME,
        20,
        START,
        END,
        ZONE,
    )
    assert generic and generic[0].title == "Marché alimentaire — Mordelles"
    assert generic[0].place == "Mordelles"

    wiki_market = osm_markets(
        [
            {
                "type": "way",
                "id": 181394846,
                "center": {"lat": 48.11, "lon": -1.68},
                "tags": {
                    "amenity": "marketplace",
                    "name": "Marché des Lices",
                    "opening_hours": "Sa 07:45-13:30",
                    "wikipedia": "fr:Marché des Lices",
                },
            }
        ],
        HOME,
        20,
        START,
        END,
        ZONE,
    )
    assert wiki_market and wiki_market[0].url == "https://www.google.com/maps/dir/?api=1&destination=48.11000,-1.68000"

    assert osm_markets(elements, HOME, 20, START, END, ZONE, Taste.of(["music"], ())) == []


def test_merge_outings_deduplicates_same_day_market():
    oa = Outing(
        uid="oa1",
        title="Marché Villejean",
        kind="market",
        start=datetime(2026, 6, 12, 7, 45, tzinfo=ZONE),
        end=datetime(2026, 6, 12, 12, 45, tzinfo=ZONE),
        place="Villejean",
        address="Rennes",
        km=1.0,
        age_min=None,
        age_max=None,
        about="OpenAgenda",
        conditions="",
        url="https://openagenda.com/x",
        full=False,
        long_run=False,
    )
    osm_dup = replace(oa, uid="osm-node-1", km=1.2, about="OSM")
    osm_other = replace(oa, uid="osm-node-2", title="Marché Hoche", km=1.4)
    merged = merge_outings([oa], [osm_dup, osm_other])
    assert [o.uid for o in merged] == ["oa1", "osm-node-2"]
