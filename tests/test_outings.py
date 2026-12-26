"""What the open data becomes."""

import json
from datetime import date, datetime

import pytest

from custom_components.sorties_france.outings import distance, kind_of, read, weekend

from .common import HOME, event, events, slot

START = datetime.fromisoformat("2026-06-10T10:00:00+02:00")
END = datetime.fromisoformat("2026-06-25T00:00:00+02:00")
PLACE = (HOME["latitude"], HOME["longitude"])


def outings(items):
    return read(items, PLACE, 20, START, END)


def test_one_outing_per_date_and_only_those_to_go_to():
    found = outings(events())
    assert [(o.uid, o.start.day) for o in found if not o.long_run] == [
        ("3", 10),
        ("1", 13),
        ("2", 13),
        ("2", 14),
        ("8", 14),
        ("3", 20),
    ]
    assert {o.uid for o in found if o.long_run} == {"4"}
    by_id = {o.uid: o for o in found}
    assert (by_id["2"].age_min, by_id["2"].age_max, round(by_id["2"].km, 1)) == (4, 10, 5.6)
    assert by_id["8"].full and by_id["8"].url == ""
    assert by_id["1"].url.startswith("https://")


def test_odd_answers_are_left_out_not_raised():
    odd = [
        event("a", "Sans créneau", timings=None, firstdate_begin="2026-06-12T10:00:00+02:00"),
        event("b", "Créneaux illisibles", slot(12, 9), timings="[{"),
        event("c", "Sans fuseau", timings=json.dumps([{"begin": "2026-06-12T10:00:00", "end": None}])),
        event("d", "Fin avant le début", timings=json.dumps([{**slot(12, 9), "end": slot(12, 8)["begin"]}])),
        event("e", "Coordonnées", slot(12, 9), location_coordinates={"lat": "x", "lon": None}),
        event("f", "Âge", slot(12, 9), age_min="six", age_max=-3, status="?", attendancemode=[1]),
        event("g", "", slot(12, 9)),
    ]
    found = {o.uid: o for o in outings(odd)}
    assert set(found) == {"a", "b", "d", "f"}
    assert (found["d"].end - found["d"].start).seconds == 3600
    assert (found["f"].age_min, found["f"].age_max) == (None, None)


@pytest.mark.parametrize(
    ("title", "keywords", "kind"),
    [
        ("Marché de Noël", "", "market"),
        ("Marche nordique en forêt", "", "sport"),
        ("Démarches en ligne", "", "other"),
        ("Atelier vitraux en papier", "", "workshop"),
        ("Contes d’hiver", "", "reading"),
        ("Fanfare sous le kiosque", "", "music"),
        ("Les Fourberies de Scapin", "théâtre, famille", "show"),
        ("Ciné-débat", "", "cinema"),
        ("Visite du château", "", "visit"),
        ("Balade à la rencontre des oiseaux", "", "nature"),
        ("Fête du village", "", "party"),
        ("Rendez-vous", "", "other"),
    ],
)
def test_kinds(title, keywords, kind):
    assert kind_of(title, keywords) == kind


def test_the_weekend_and_what_is_left_of_it():
    assert weekend(date(2026, 6, 10)) == (date(2026, 6, 13), date(2026, 6, 14))
    assert weekend(date(2026, 6, 13)) == (date(2026, 6, 13), date(2026, 6, 14))
    assert weekend(date(2026, 6, 14)) == (date(2026, 6, 14), date(2026, 6, 14))
    assert weekend(date(2026, 6, 15))[0] == date(2026, 6, 20)


def test_distance():
    assert round(distance(48.8566, 2.3522, 45.7640, 4.8357)) == 391
