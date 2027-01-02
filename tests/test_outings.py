"""What the open data becomes."""

import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from custom_components.sorties_france.outings import (
    INTERESTS,
    KIND_NAMES,
    MARKET_PRODUCTS,
    Taste,
    distance,
    kind_of,
    nearest,
    producers_of,
    products_of,
    read,
    weekend,
)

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


def every(days):
    """An event on the days of June 2026 told by their numbers, May and July included (0 is 31 May)."""
    first = datetime.fromisoformat("2026-05-31T09:00:00+02:00")
    slots = [
        {"begin": (first + timedelta(days=d)).isoformat(), "end": (first + timedelta(days=d, hours=2)).isoformat()}
        for d in days
    ]
    return event("r", "Marché", *slots)


def test_a_weekly_market_is_not_an_exhibition():
    weekly = outings([every(range(-29, 60, 7))])
    assert [(o.start.day, o.long_run) for o in weekly] == [(13, False), (20, False)]
    # Two days a week neither; every day but Monday and Tuesday is one, to its last day.
    assert not any(o.long_run for o in outings([every([13, 14, 20, 21])]))
    assert all(o.long_run for o in outings([every([10, 11, 12, 13, 14, 17, 18, 19, 20, 21])]))


def test_too_many_outings_leave_every_day_its_nearest():
    items = [event(str(i), "Concert", slot(10 + i % 3, 20), north=i / 10000) for i in range(90)]
    items += [event(f"s{i}", "Fête", slot(13, 15), north=i / 1000) for i in range(10)]
    found = outings(items)
    assert nearest(found, 100, START.tzinfo) == found
    kept = nearest(found, 40, START.tzinfo)
    assert [sum(o.start.day == day for o in kept) for day in (10, 11, 12, 13)] == [10, 10, 10, 10]
    assert max(o.km for o in kept if o.start.day == 10) < min(
        o.km for o in found if o.start.day == 10 and o not in kept
    )
    assert kept == sorted(kept, key=lambda o: (o.start, o.long_run, o.km))


@pytest.mark.parametrize(
    ("title", "kind"),
    [
        ("Marche gourmande", "nature"),
        ("Marché gourmand", "market"),
        ("MARCHE DE NOEL", "market"),
        ("Marche\u0301 aux fleurs", "market"),
        ("Opération portes ouvertes", "visit"),
        ("Un opéra pour tous", "music"),
        ("Marche nordique", "sport"),
        ("Travaux en cours", "other"),
        ("New Year Comedy Club", "show"),
        ("Réveillon sur la Seine", "party"),
        ("Dîner croisière", "visit"),
    ],
)
def test_words_that_look_alike(title, kind):
    assert kind_of(title) == kind


def test_the_types_and_the_interests_chosen():
    items = [
        event("jazz", "Concert de jazz"),
        event("rock", "Concert", keywords_fr=["rock"]),
        event("stars", "Soirée au jardin", description_fr="Une nuit d'astronomie au télescope"),
        event("wine", "Rencontre", keywords_fr=["Œnologie"]),
        event("box", "Salon Lego", description_fr="Des briques"),
        event("late", "Spectacle en train de naître"),
    ]
    for item in items:
        item["timings"] = json.dumps([slot(12, 9)])

    def kept(kinds=(), interests=()):
        return {o.uid for o in read(items, PLACE, 20, START, END, Taste.of(kinds, interests))}

    assert len(kept()) == 6
    assert kept(["music"]) == {"jazz", "rock"}
    assert kept([], ["astronomie", "vin"]) == {"stars", "wine"}
    # Either is enough; one's own words, whatever their case, accents and plural, but whole.
    assert kept(["music"], ["astronomie"]) == {"jazz", "rock", "stars"}
    assert kept([], ["LEGOS"]) == {"box"} and kept([], ["télescopes"]) == {"stars"}
    assert kept([], ["leg"]) == set() and kept([], ["("]) == set() and len(kept([], [" "])) == 6
    assert kept([], ["trains et véhicules anciens"]) == set()


def test_every_type_has_its_name_everywhere():
    root = Path(__file__).parents[1]
    card = (root / "src/sorties-card/outing-data.js").read_text()
    listed = card.split("export const KINDS = [", 1)[1].split("]", 1)[0]
    assert tuple(re.findall(r'"(\w+)"', listed)) == KIND_NAMES
    for path in (root / "custom_components/sorties_france/translations").glob("*.json"):
        assert set(json.loads(path.read_text())["selector"]["kinds"]["options"]) == set(KIND_NAMES), path.stem
    # Each interest offered finds its own name.
    for name in INTERESTS:
        assert Taste.of([], [name]).wants("other", name), name


def test_the_weekend_and_what_is_left_of_it():
    assert weekend(date(2026, 6, 10)) == (date(2026, 6, 13), date(2026, 6, 14))
    assert weekend(date(2026, 6, 13)) == (date(2026, 6, 13), date(2026, 6, 14))
    assert weekend(date(2026, 6, 14)) == (date(2026, 6, 14), date(2026, 6, 14))
    assert weekend(date(2026, 6, 15))[0] == date(2026, 6, 20)


def test_halles_en_commun_is_not_a_market():
    assert kind_of("Explorez la friche !", "", "Promenades guidées mensuelles aux Halles en Commun") != "market"
    assert kind_of("Marché des Halles") == "market"


def test_distance():
    assert round(distance(48.8566, 2.3522, 45.7640, 4.8357)) == 391


def test_market_products_and_expected_producers():
    raw_market = event(
        "m1",
        "Marché des producteurs",
        slot(13, 9),
        description_fr=(
            "Légumes bio, fromages de chèvre, miel et pain au levain.\n"
            "Producteurs présents : Ferme du Moulin, La Chèvrerie Verte et Rucher des Pins.\n"
            "Horaires : 9h à 13h."
        ),
    )
    found = outings([raw_market])
    assert len(found) == 1
    shown = found[0].shown()
    assert shown["products"] == ["vegetables", "cheese", "bread", "honey"]
    assert shown["producers"] == ["Ferme du Moulin", "La Chèvrerie Verte", "Rucher des Pins"]
    assert "fruits" not in shown["products"], "pommes de terre / absent fruits are not invented"

    # Non-market events and markets without listed producers stay empty.
    concert = event("c1", "Concert au village", slot(13, 20), description_fr="Producteurs : Ferme X. Fromages.")
    plain_market = event("m2", "Marché hebdomadaire", slot(13, 9), description_fr="Producteurs locaux nombreux.")
    assert products_of("music", "Concert", "", "fromages") == ()
    assert producers_of("music", "Producteurs : Ferme X") == ()
    res = {o.uid: o for o in outings([concert, plain_market])}
    assert res["c1"].products == () and res["c1"].producers == ()
    assert res["m2"].products == () and res["m2"].producers == ()

    # pommes de terre matches vegetables, not fruits.
    assert products_of("market", "Marché", "", "Vente de pommes de terre") == ("vegetables",)

    # Every market product name matches the frontend constant.
    root = Path(__file__).parents[1]
    card = (root / "src/sorties-card/outing-data.js").read_text()
    listed = card.split("export const MARKET_PRODUCTS = [", 1)[1].split("]", 1)[0]
    assert tuple(re.findall(r'"(\w+)"', listed)) == tuple(name for name, _ in MARKET_PRODUCTS)
