"""What the open data becomes: outings, one per date, with their kind, their distance and who they are for."""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, tzinfo
from math import asin, cos, radians, sin, sqrt
from typing import Any

from homeassistant.util import dt as dt_util

from .const import LONG_RUN_DAYS

# The statuses of OpenAgenda left out: moved online, postponed, cancelled. A full one is said full.
GONE = {3, 4, 6}
FULL = 5
ONLINE = 2
MAX_TEXT = 600

# The kind of an outing, from the words of its title, then of its keywords: the first that matches.
KINDS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (kind, re.compile(rf"\b(?:{words})"))
    for kind, words in (
        (
            "market",
            r"halles?\b|marches? (?:de noel|de producteurs|des producteurs|aux puces|artisanal|fermier|nocturne)"
            r"|brocante|vide[- ]grenier|braderie|foire|puces\b"
            r"|bourse (?:aux|d)",
        ),
        ("workshop", r"ateliers?|stages?\b|initiation|cours\b|fabri(?:que|cation)|bricol|poterie|couture|cuisine"),
        (
            "reading",
            r"contes?\b|lectures?\b|bebes? lecteurs?|bibliotheque|mediatheque|dedicace|livres?\b|histoires?\b|poesie",
        ),
        (
            "music",
            r"concerts?|musi(?:que|cal)|fanfare|chorale?|orchestre|operas?\b|jazz|rock\b|dj\b"
            r"|recital|gospel|symphon|quatuor|en tournee|live\b|bal\b|chansons?|fest[- ]noz",
        ),
        (
            "show",
            r"theatre|spectacles?|cirque|marionnettes?|danse|humour"
            r"|humoriste|comed(?:ie|y|ien)|stand[- ]up|one[- ](?:wo)?man|cabaret"
            r"|magie|clowns?|ballet|improvisation",
        ),
        ("cinema", r"cine|films?\b|projection|court[- ]metrages?"),
        ("exhibition", r"expo|musees?|vernissage|galerie|peinture|photograph|sculpture"),
        (
            "sport",
            r"course\b|trail|sports?|match|tournoi|randonnee velo|velo|yoga|marche nordique|escalade|natation|football",
        ),
        (
            "nature",
            r"balades?|randonnees?|marches?\b|nature|jardins?|oiseaux|foret|promenades?|plantes?|astronomie",
        ),
        ("visit", r"visites?|croisieres?|patrimoine|chateau|decouverte|portes ouvertes"),
        ("talk", r"conferences?|debats?|rencontres?|cafe\b|table ronde|seminaire|reunion"),
        (
            "party",
            r"fetes?|festival|carnaval|reveillon|party\b|soiree dansante"
            r"|feu d'artifice|noel|kermesse|animations?|jeux?\b|loto\b",
        ),
    )
)


KIND_NAMES = (*(kind for kind, _ in KINDS), "other")

# Food-market product categories matched only when kind == "market", strictly from organiser text.
MARKET_PRODUCTS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (product, re.compile(rf"\b(?:{words})"))
    for product, words in (
        ("vegetables", r"legumes?|maraich|primeurs?|pommes? de terre"),
        ("fruits", r"fruits?(?! de mer)|vergers?|pommes?(?! de terre)\b|poires?|fraises?|cerises?"),
        ("cheese", r"fromages?|laitiers?|yaourts?|beurre|cremerie"),
        ("bread", r"pains?\b|boulang|brioches?|viennoiser|farines?"),
        ("meat", r"viandes?|boucher|charcut|volailles?|oeufs?|poulets?|porc\b|boeuf|agneau"),
        ("fish", r"poissons?|poissonn|fruits? de mer|huitres?|coquillages?|crustaces?"),
        ("honey", r"miels?\b|apicult|confitures?"),
        ("wine", r"vins?\b|cidres?|bieres?|vigneron|brasserie|spiritueux"),
        ("flowers", r"fleurs?|plantes?|horticult|pepiniere|bouquets?"),
        ("bakery", r"patisser|crepes?|galettes?|biscuits?|gateaux?|chocolats?"),
    )
)
MARKET_PRODUCT_NAMES = tuple(product for product, _ in MARKET_PRODUCTS)

_PRODUCER_SECTION = re.compile(
    r"(?:producteurs?(?:\s+(?:pr[eé]sents?|attendus?|invit[eé]s?|exposants?))?|exposants?|avec la pr[eé]sence de)"
    r"\s*[:\-–]\s*([^\n]+)",
    re.IGNORECASE,
)
_NEXT_LABEL = re.compile(
    r"\s+(?:horaires?|tarifs?|entr[eé]e|infos?|informations?|renseignements?|contact|lieu|t[eé]l|t[eé]l[eé]phone|https?)\b\s*[:\-–]?",
    re.IGNORECASE,
)
_IGNORED_PRODUCERS = {
    "etc",
    "autres",
    "nombreux",
    "plusieurs",
    "sur place",
    "entree libre",
    "producteurs locaux",
    "artisans locaux",
}

# The interests offered, in French as the events are, and the words that tell them. Any other word can be typed.
INTERESTS: dict[str, str] = {
    "animaux": r"animaux|animal|chiens?\b|chats?\b|chevaux|cheval\b|equitation|equestre|zoo|ferme\b|oiseaux|ornitholog",
    "artisanat et loisirs créatifs": r"artisan|loisirs? creatifs?|couture|tricot|crochet\b|poterie|ceramique|broderie"
    r"|origami|scrapbooking|bricolage|vannerie",
    "astronomie": r"astronom|planetarium|observatoire|voie lactee|ciel etoile|telescope",
    "bandes dessinées et mangas": r"bandes? dessinees?|bd\b|mangas?\b|comics?\b|japanim",
    "bien-être": r"bien[- ]etre|yoga|meditation|sophrolog|relaxation|pilates|qi gong",
    "brocantes": r"brocante|vide[- ]grenier|braderie|puces\b|bourse (?:aux|d)|antiquites?|ressourcerie",
    "cinéma": r"cine|films?\b|court[- ]metrages?",
    "cuisine": r"cuisine|culinaire|gastronom|recettes?\b|patisserie|degustation|gourmand",
    "danse": r"dans(?:e|er|es|ant|ante|eurs?|euses?)\b|bal\b|ballet|choregraph|salsa|tango|fest[- ]noz",
    "environnement": r"environnement|ecolog|climat(?:ique)?\b|biodiversite|zero dechet|recyclage|compost",
    "généalogie": r"genealog",
    "histoire et patrimoine": r"patrimoine|historique|histoire (?:locale|de france|de l'art)|archeolog|medieval|chateau"
    r"|archives",
    "informatique et numérique": r"informatique|numerique|robot|programmation|fablab|impression 3d"
    r"|intelligence artificielle",
    "jardinage": r"jardin|semis|botanique|potager|plantes?\b|bouture|horticult",
    "jazz et blues": r"jazz|blues\b|swing\b",
    "jeux de société": r"jeux? de societe|jeux? de plateau|jeux? de role|echecs\b|ludotheque|tarot|belote|scrabble",
    "jeux vidéo": r"jeux? videos?|gaming|e-?sport|retro[- ]?gaming",
    "langues étrangères": r"langues? (?:etrangeres?|vivantes?)|conversation en|cafe[- ]langues?|anglais\b"
    r"|espagnol\b|allemand\b",
    "lecture": r"lectures?\b|livres?\b|litterature|litteraire|bibliotheque|mediatheque|romans?\b|poesie|dedicace",
    "musique classique": r"musiques? (?:classique|baroque|de chambre)|symphon|orchestre|operas?\b|quatuor"
    r"|recital|philharmoni",
    "peinture et dessin": r"peinture|peindre|dessin(?:er|s)?\b|aquarelle|croquis|pastel\b|illustration",
    "photographie": r"photograph|photos?\b",
    "randonnée": r"randonnee|rando\b|balades?\b|marche nordique|trek",
    "rock et métal": r"rock\b|metal\b|punk\b|hard rock",
    "sciences": r"scien[ct]|chimie|physicien|mathematiques?|experiences? scientifiques?",
    "théâtre": r"theatr|comedie\b|improvisation|impro\b",
    "trains et véhicules anciens": r"trains? (?:miniatures?|anciens?|touristiques?|a vapeur)|petits? trains?"
    r"|ferroviaire|modelisme|voitures? anciennes?|vehicules? anciens?|vieux tracteurs",
    "vélo": r"velos?\b|cyclis|cyclotourisme|vtt\b|bmx\b",
    "vin": r"vins?\b|oenolog|vigneron|vignoble|viticol|caviste",
}


@dataclass(frozen=True, slots=True)
class Taste:
    """The types and the interests chosen; an outing of either is wanted, all of them without any."""

    kinds: frozenset[str] = frozenset()
    interests: tuple[re.Pattern[str], ...] = ()

    @classmethod
    def of(cls, kinds: Iterable[str], interests: Iterable[str]) -> Taste:
        """From the options: an interest offered has its words, one typed is looked for as it is, one or several."""
        words = []
        for interest in interests:
            if known := INTERESTS.get(interest):
                words.append(known)
            elif typed := _plain(interest).strip():
                singular = typed[:-1] if typed[-1] in "sx" and len(typed) > 3 else typed
                words.append(rf"{re.escape(singular)}[sx]?(?!\w)")
        return cls(frozenset(kinds), tuple(re.compile(rf"(?<!\w)(?:{word})") for word in words))

    def wants(self, kind: str, *texts: str) -> bool:
        """Is an event of this type, with these texts, to be shown?"""
        if not self.kinds and not self.interests:
            return True
        if kind in self.kinds:
            return True
        plain = [_plain(text) for text in texts] if self.interests else []
        return any(words.search(text) for words in self.interests for text in plain)


ANYTHING = Taste()


@dataclass(frozen=True, slots=True)
class Outing:
    """An event at one of its dates."""

    uid: str
    title: str
    kind: str
    start: datetime
    end: datetime
    place: str
    address: str
    km: float
    age_min: int | None
    age_max: int | None
    about: str
    conditions: str
    url: str
    full: bool
    # On many days (an exhibition): told after the others.
    long_run: bool
    products: tuple[str, ...] = ()
    producers: tuple[str, ...] = ()

    @property
    def id(self) -> str:
        """The event and its date."""
        return f"{self.uid}@{int(self.start.timestamp())}"

    def shown(self) -> dict[str, Any]:
        """What the cards are given."""
        return {
            "id": self.id,
            "title": self.title,
            "kind": self.kind,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "place": self.place,
            "address": self.address,
            "km": round(self.km, 1),
            "age_min": self.age_min,
            "age_max": self.age_max,
            "about": self.about,
            "conditions": self.conditions,
            "url": self.url,
            "full": self.full,
            "long_run": self.long_run,
            "products": list(self.products),
            "producers": list(self.producers),
        }


def distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Kilometres between two places."""
    p1, p2 = radians(lat1), radians(lat2)
    a = sin((p2 - p1) / 2) ** 2 + cos(p1) * cos(p2) * sin(radians(lon2 - lon1) / 2) ** 2
    return 12742 * asin(sqrt(a))


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFC", text).casefold().replace("’", "'").replace("œ", "oe")
    # Without its accent, « marché » (a market) would read « marche » (a walk)
    folded = unicodedata.normalize("NFD", text.replace("marché", "halle"))
    text = "".join(c for c in folded if not unicodedata.combining(c))
    # Turns of phrase that hold the word of a type
    return re.sub(r"\b(?:au|en) cours\b|\bde nature a\b|\b(?:en|mis) jeu\b", " ", text)


def kind_of(title: str, keywords: str = "", about: str = "") -> str:
    """The kind of an event, from its title first, then the rest; `other` when no word tells it."""
    for text in (_plain(title), _plain(keywords), _plain(about)):
        for kind, words in KINDS:
            if words.search(text):
                return kind
    return "other"


def products_of(kind: str, title: str, keywords: str = "", about: str = "") -> tuple[str, ...]:
    """Canonical food-market products mentioned in organiser text, in display order."""
    if kind != "market":
        return ()
    plain = _plain(" ".join((title, keywords, about)))
    return tuple(name for name, pattern in MARKET_PRODUCTS if pattern.search(plain))


def _raw_text(value: Any) -> str:
    if isinstance(value, list):
        return "\n".join(str(item) for item in value)
    return str(value or "")


def producers_of(kind: str, *texts: str) -> tuple[str, ...]:
    """Expected producers explicitly listed after a producer/exhibitor heading on a market."""
    if kind != "market":
        return ()
    found: list[str] = []
    seen: set[str] = set()
    for raw in texts:
        for match in _PRODUCER_SECTION.finditer(raw):
            chunk = _NEXT_LABEL.split(match.group(1), maxsplit=1)[0]
            chunk = chunk.split(". ", maxsplit=1)[0].rstrip(". ")
            for part in re.split(r"[,;•|]|\s+et\s+", chunk):
                name = re.sub(r"^[\s\-–•*]+", "", part).strip(" .")
                key = _plain(name)
                if len(name) < 2 or len(name) > 60 or key in seen or key in _IGNORED_PRODUCERS:
                    continue
                seen.add(key)
                found.append(name)
                if len(found) >= 12:
                    return tuple(found)
    return tuple(found)


def _text(value: Any) -> str:
    if isinstance(value, list):
        value = ", ".join(str(item) for item in value)
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    return text if len(text) <= MAX_TEXT else f"{text[: MAX_TEXT - 1].rstrip()}…"


def _parsed(value: Any) -> Any:
    """A field that holds JSON, as text or not."""
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return None
    return value


def _code(value: Any) -> int | None:
    """The number of a status or of an attendance mode: `{"id": 1, …}`, or the number itself."""
    value = _parsed(value)
    value = value.get("id") if isinstance(value, dict) else value
    return value if isinstance(value, int) else None


def _age(value: Any) -> int | None:
    try:
        age = int(value)
    except (TypeError, ValueError):
        return None
    return age if 0 <= age <= 120 else None


def _dates(event: dict[str, Any]) -> list[tuple[datetime, datetime]]:
    slots = _parsed(event.get("timings"))
    if not isinstance(slots, list) or not slots:
        slots = [{"begin": event.get("firstdate_begin"), "end": event.get("firstdate_end")}]
    dates = []
    for slot in slots:
        if not isinstance(slot, dict):
            continue
        start = dt_util.parse_datetime(str(slot.get("begin")))
        end = dt_util.parse_datetime(str(slot.get("end")))
        if start is None or start.tzinfo is None:
            continue
        dates.append((start, end if end and end.tzinfo and end > start else start + timedelta(hours=1)))
    return sorted(dates)


def _outings_of(
    event: dict[str, Any], home: tuple[float, float], radius: float, start: datetime, end: datetime, taste: Taste
) -> list[Outing]:
    where = event.get("location_coordinates")
    title = _text(event.get("title_fr"))
    status = _code(event.get("status"))
    if not isinstance(where, dict) or not title or status in GONE or _code(event.get("attendancemode")) == ONLINE:
        return []
    try:
        km = distance(*home, float(where["lat"]), float(where["lon"]))
    except (KeyError, TypeError, ValueError):
        return []
    if km > radius:
        return []
    raw_about = _raw_text(event.get("description_fr"))
    raw_conditions = _raw_text(event.get("conditions_fr"))
    keywords, about = _text(event.get("keywords_fr")), _text(raw_about)
    kind = kind_of(title, keywords, about)
    if not taste.wants(kind, title, keywords, about):
        return []
    products = products_of(kind, title, keywords, about)
    producers = producers_of(kind, raw_about, raw_conditions)
    dates = _dates(event)
    days = {begin.date() for begin, _ in dates}
    url = str(event.get("canonicalurl") or "")
    place, city = _text(event.get("location_name")), _text(event.get("location_city"))
    shared: dict[str, Any] = {
        "uid": str(event.get("uid")),
        "title": title,
        "kind": kind,
        "place": place or city,
        "address": _text(event.get("location_address")) or city,
        "km": km,
        "age_min": _age(event.get("age_min")),
        "age_max": _age(event.get("age_max")),
        "about": about,
        "conditions": _text(raw_conditions),
        "url": url if url.startswith("https://") else "",
        "full": status == FULL,
        "products": products,
        "producers": producers,
    }
    return [
        Outing(start=begin, end=over, long_run=_runs(days, begin.date()), **shared)
        for begin, over in dates
        if over > start and begin < end
    ]


def _runs(days: set[date], day: date) -> bool:
    """Is an event there nearly every day around this one? A market every Saturday, all year long, is not."""
    return sum(day + timedelta(days=n) in days for n in range(-3, 4)) > LONG_RUN_DAYS


def nearest(outings: list[Outing], most: int, zone: tzinfo) -> list[Outing]:
    """All of them, or as many of each day as fit in `most`: the nearest, the exhibitions last. No day goes missing."""
    if len(outings) <= most:
        return outings
    days: dict[date, list[Outing]] = {}
    for outing in sorted(outings, key=lambda o: (o.long_run, o.km)):
        days.setdefault(outing.start.astimezone(zone).date(), []).append(outing)
    ranked = sorted(
        ((rank, day, outing) for day, of_day in days.items() for rank, outing in enumerate(of_day)),
        key=lambda item: item[:2],
    )
    kept = {outing.id for _, _, outing in ranked[:most]}
    return [outing for outing in outings if outing.id in kept]


def read(
    events: Iterable[dict[str, Any]],
    home: tuple[float, float],
    radius: float,
    start: datetime,
    end: datetime,
    taste: Taste = ANYTHING,
) -> list[Outing]:
    """The outings within the radius between two instants, in the order of their dates; the same one is told once."""
    outings: dict[str, Outing] = {}
    for event in events:
        for outing in _outings_of(event, home, radius, start, end, taste):
            outings.setdefault(outing.id, outing)
    return sorted(outings.values(), key=lambda o: (o.start, o.long_run, o.km))


def weekend(today: date) -> tuple[date, date]:
    """This weekend, or what is left of it: Saturday and Sunday, Sunday alone when it is Sunday."""
    sunday = today + timedelta(days=6 - today.weekday())
    return max(today, sunday - timedelta(days=1)), sunday


def between(outings: Iterable[Outing], first: date, last: date, now: datetime, zone: tzinfo) -> list[Outing]:
    """The outings of some days that are not over; those that run for long are left out."""
    return [o for o in outings if not o.long_run and o.end > now and first <= o.start.astimezone(zone).date() <= last]
