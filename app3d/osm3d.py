"""OpenStreetMap-gegevens voor de 3D-wereld: gebouwen, landgebruik, water, wegen, bomen, heggen, lantaarnpalen."""

from __future__ import annotations

import math

import httpx
import numpy as np

from app.route import Route

from .functies import QUERY
from .omgeving import QUERY as QUERY2
from .overpass import vraag

VAK = 6000.0  # m: zo groot is een vraag hooguit. Weinig grote vragen gaan veel sneller dan veel kleine (overpass.py)


def _query(kader: str) -> str:
    """Alles in een vak: 'zuid,west,noord,oost'."""
    extra = (QUERY + QUERY2).replace("({a})", "")  # winkels, scholen (functies.py), monumenten, spoor... (omgeving.py)
    return f"""[out:json][timeout:180][maxsize:536870912][bbox:{kader}];
(
 way["building"];
 relation["building"];
 way["building:part"];
 relation["building:part"];
 way["landuse"];
 relation["landuse"];
 way["natural"~"^(wood|scrub|water|heath|grassland|sand|beach|wetland|tree_row)$"];
 relation["natural"~"^(wood|water|scrub|heath)$"];
 way["leisure"~"^(park|garden|pitch|golf_course)$"];
 way["waterway"~"^(river|canal|stream|ditch|riverbank)$"];
 way["highway"];
 way["barrier"~"^(hedge|fence|wall|guard_rail|retaining_wall)$"];
 way["railway"="rail"];
 node["natural"="tree"];
 node["highway"~"^(street_lamp|traffic_signals|crossing|bus_stop|give_way|stop)$"];
 node["traffic_sign"];
 way["power"="plant"]["plant:source"="solar"];
 node["man_made"~"^(street_cabinet|pumping_station)$"];
 node["vending"="parking_tickets"];
 node["traffic_calming"~"^(bump|hump|table|cushion)$"];
 node["place"~"^(city|town|village|hamlet|suburb|neighbourhood)$"];
 node["amenity"~"^(bench|waste_basket|post_box|bicycle_parking|drinking_water|bicycle_repair_station|compressed_air|parking_ticket_machine)$"];
 node["leisure"="picnic_table"];
{extra});
out geom;"""


def _vakken(route: Route, radius: float) -> list[str]:
    """De strook langs de route in rechthoeken van hooguit VAK meter, elk zo krap mogelijk om de route heen."""
    r = route.resample(60)
    m = 111320.0
    k = m * math.cos(math.radians(float(r.lat[0])))
    x, y = (r.lon - r.lon.min()) * k, (r.lat - r.lat.min()) * m
    groep: dict = {}
    n = [max(1, math.ceil(float(v.max()) / VAK)) for v in (x, y)]
    for i, (a, b) in enumerate(zip(x, y)):
        sl = tuple(min(q - 1, int(v / max(1.0, float(w.max())) * q)) for v, w, q in ((a, x, n[0]), (b, y, n[1])))
        groep.setdefault(sl, []).append(i)
    uit = []
    for _, i in sorted(groep.items()):
        la, lo = r.lat[i], r.lon[i]
        dla, dlo = (radius + 60) / m, (radius + 60) / k
        uit.append(f"{la.min() - dla:.5f},{lo.min() - dlo:.5f},{la.max() + dla:.5f},{lo.max() + dlo:.5f}")
    return uit


def _langs(els: list, route: Route, radius: float) -> list:
    """Alleen wat binnen `radius` meter van de route ligt; een vak bevat ook de hoeken eromheen."""
    from shapely import LineString, Point, STRtree

    r = route.resample(20)
    m = 111320.0
    la0, lo0 = float(r.lat[0]), float(r.lon[0])
    k = m * math.cos(math.radians(la0))
    P = np.column_stack([(r.lon - lo0) * k, (r.lat - la0) * m])
    boom = STRtree([LineString(P[i : i + 26]) for i in range(0, len(P) - 1, 25)])

    def vormen(e):
        if "lat" in e:
            yield [e]
        if e.get("geometry"):
            yield [p for p in e["geometry"] if p]
        for lid in e.get("members") or ():
            yield from vormen(lid)

    uit = []
    for e in els:
        for g in vormen(e):
            if not g:
                continue
            q = [((p["lon"] - lo0) * k, (p["lat"] - la0) * m) for p in g]
            v = LineString(q) if len(q) > 1 else Point(q[0])
            if len(boom.query(v, predicate="dwithin", distance=radius)):
                uit.append(e)
                break
    return uit


def fetch_corridor(
    route: Route, radius: int = 300, client: httpx.Client | None = None, progress=None, cache=None, sleep=None
) -> list:
    """OSM rond de route, in vakken van hooguit 6 km. Het resultaat wordt bewaard (cache): opnieuw bouwen hoeft het niet
    opnieuw op te halen. progress(i, n, tekst): tekst vertelt het als een server druk is."""
    import hashlib
    import json

    r = route.resample(120)
    # sleutel: grof (lengte, begin, eind, middenpunt) zodat een fijner hoogteprofiel de cache niet ongeldig maakt
    mid = len(r.lat) // 2
    # eu5 haalt ook afzonderlijke bouwdelen op. Oudere versies blijven bruikbaar als Overpass uitvalt.
    key, *vorige = (
        hashlib.sha1(
            f"{v}|{radius}|{round(route.length, -1)}|{r.lat[0]:.4f},{r.lon[0]:.4f}|{r.lat[-1]:.4f},{r.lon[-1]:.4f}|"
            f"{r.lat[mid]:.3f},{r.lon[mid]:.3f}".encode()
        ).hexdigest()[:16]
        for v in ("eu5", "eu4", "eu3", "eu2")
    )
    oud = None
    if cache is not None and cache.exists():
        try:
            c = json.loads(cache.read_text("utf-8"))
            if c.get("key") == key:
                return c["elements"]
            if c.get("key") in vorige:
                oud = c["elements"]
        except (ValueError, KeyError):
            pass
    vakken = _vakken(route, radius)
    progress = progress or (lambda i, n, tekst="": None)
    seen, out = set(), []
    for i, vak in enumerate(vakken):
        progress(i, len(vakken), "")
        try:
            els = vraag(_query(vak), client, sleep, lambda t, i=i: progress(i, len(vakken), t))
        except RuntimeError:
            if oud is None:
                raise
            print("Overpass onbereikbaar: ik gebruik de eerder opgehaalde kaart (zonder nieuwere soorten gebouwen)")
            return oud
        for el in els:
            k = (el.get("type"), el.get("id"))
            if el.get("id") is None or k not in seen:
                seen.add(k)
                out.append(el)
    out = _langs(out, route, radius)
    progress(len(vakken), len(vakken), "")
    if cache is not None:
        try:
            cache.write_text(json.dumps({"key": key, "elements": out}), "utf-8")
        except OSError:
            pass
    return out


def fetch_places(route: Route, margin_deg: float = 0.04, cache=None, client: httpx.Client | None = None) -> list:
    """Plaatsnamen (stad, dorp, gehucht, wijk) in een ruim vak rond de route (± 4 km), voor de minimap."""
    import json

    if cache is not None and cache.exists():
        try:
            return json.loads(cache.read_text("utf-8"))["elements"]
        except (ValueError, KeyError, OSError):
            pass
    r = route.resample(200)
    s_, w_, n_, e_ = (
        r.lat.min() - margin_deg,
        r.lon.min() - margin_deg * 1.5,
        r.lat.max() + margin_deg,
        r.lon.max() + margin_deg * 1.5,
    )
    q = f"""[out:json][timeout:60];node["place"~"^(city|town|village|hamlet|suburb|neighbourhood|locality)$"]["name"]({s_:.4f},{w_:.4f},{n_:.4f},{e_:.4f});out;"""
    els = vraag(q, client)
    if cache is not None:
        try:
            cache.write_text(json.dumps({"elements": els}), "utf-8")
        except OSError:
            pass
    return els


# ------------------------------------------------------------------ indeling

LAND = {  # klasse -> (kleur RGB 0..1, prioriteit)
    "meadow": ((0.42, 0.62, 0.27), 1),
    "farmland": ((0.62, 0.66, 0.33), 2),
    "grass": ((0.38, 0.64, 0.28), 3),
    "forest": ((0.22, 0.36, 0.16), 4),
    "scrub": ((0.38, 0.47, 0.24), 4),
    "heath": ((0.50, 0.45, 0.32), 4),
    "residential": ((0.47, 0.55, 0.36), 3),
    "industrial": ((0.55, 0.55, 0.52), 3),
    "sand": ((0.84, 0.78, 0.60), 5),
    "wetland": ((0.36, 0.50, 0.33), 4),
    "water": ((0.20, 0.38, 0.52), 9),
    "park": ((0.32, 0.58, 0.26), 4),
    "pitch": ((0.34, 0.61, 0.27), 6),
    "rail": ((0.42, 0.38, 0.33), 7),
    "rock": ((0.56, 0.54, 0.51), 5),
    "snow": ((0.92, 0.93, 0.95), 6),
}


def land_class(tags: dict) -> str | None:
    """Vertaalt de tags van een stuk land naar één van onze klassen (bos, weide, akker, water, ...). None als het geen
    landgebruik is."""
    lu, nat, lei = tags.get("landuse"), tags.get("natural"), tags.get("leisure")
    if nat == "water" or lu in ("reservoir", "basin") or tags.get("waterway") == "riverbank":
        return "water"
    if lu == "forest" or nat == "wood":
        return "forest"
    if nat in ("scrub",):
        return "scrub"
    if nat == "heath":
        return "heath"
    if nat in ("bare_rock", "scree", "cliff", "shingle", "rock", "stone"):
        return "rock"
    if nat == "glacier":
        return "snow"
    if nat in ("sand", "beach"):
        return "sand"
    if nat == "wetland":
        return "wetland"
    if lu in ("farmland", "orchard", "vineyard", "plant_nursery"):
        return "farmland"
    if lu in ("meadow", "village_green") or nat == "grassland":
        return "meadow"
    if lu in ("grass", "recreation_ground", "cemetery") or lei in ("garden", "golf_course"):
        return "grass"
    if lei == "park":
        return "park"
    if lei == "pitch":
        return "pitch"
    if lu in ("residential", "retail", "commercial"):
        return "residential"
    if lu in ("industrial", "railway", "construction", "brownfield", "garages"):
        return "industrial"
    return None


ROAD_WIDTH = {
    "motorway": 11,
    "trunk": 9,
    "primary": 8,
    "secondary": 7,
    "tertiary": 6.5,
    "unclassified": 5,
    "residential": 5.5,
    "living_street": 5,
    "service": 3.5,
    "track": 3,
    "cycleway": 3,
    "path": 1.8,
    "footway": 1.6,
    "pedestrian": 6,
    "bridleway": 2,
    "steps": 1.5,
    "road": 5,
}


PAVED = ("asphalt", "concrete", "concrete:plates", "concrete:lanes", "paved", "chipseal")
KASSEIEN = ("sett", "cobblestone", "unhewn_cobblestone")  # grijze natuursteen, geen gebakken klinkers
SETTS = ("paving_stones", "bricks", *KASSEIEN, "grass_paver")
UNPAVED = (
    "gravel",
    "fine_gravel",
    "compacted",
    "unpaved",
    "dirt",
    "earth",
    "ground",
    "sand",
    "grass",
    "pebblestone",
    "mud",
)


def road_style(tags: dict):
    """(breedte m, kleur) voor een OSM-weg."""
    hw = tags.get("highway", "road")
    w = ROAD_WIDTH.get(hw.replace("_link", ""), 4.0)
    try:
        if tags.get("width"):
            w = float(str(tags["width"]).split()[0].replace(",", "."))
    except ValueError:
        pass
    surf = tags.get("surface", "")
    if hw == "cycleway" and surf in ("", "asphalt"):
        col = (0.55, 0.22, 0.20)  # rood fietspad
    elif surf in PAVED or tags.get("tracktype") == "grade1":
        col = (0.26, 0.27, 0.29)
    elif surf in SETTS:
        col = (0.40, 0.42, 0.44) if surf in KASSEIEN else (0.50, 0.40, 0.36)
    elif surf in UNPAVED or hw in (
        "track",
        "path",
        "bridleway",
    ):
        col = (0.62, 0.55, 0.42)
    elif hw in ("footway", "pedestrian"):
        col = (0.58, 0.56, 0.54)
    else:
        col = (0.26, 0.27, 0.29)  # asfalt
    return w, col


def building_params(tags: dict, area: float):
    """(wandhoogte m, dakvorm 'gable'|'flat')."""
    b = tags.get("building", "yes")
    lv = None
    try:
        if tags.get("height"):
            h = float(str(tags["height"]).split()[0].replace(",", "."))
            groot = area > 400 or b in (
                "apartments",
                "commercial",
                "industrial",
                "retail",
                "office",
                "public",
                "warehouse",
                "school",
                "hospital",
            )
            if tags.get("gf_source") and groot and not tags.get("roof:shape") and not tags.get("roof:height"):
                return max(2.5, h), "flat"  # gemeten hoogte van een groot gebouw: geen zadeldak verzinnen
            return max(2.5, h * 0.8 if tags.get("roof:shape", "gabled") != "flat" else h), tags.get(
                "roof:shape", "gable"
            )
        if tags.get("building:levels"):
            lv = float(tags["building:levels"])
    except ValueError:
        pass
    shape = tags.get("roof:shape")
    if b in ("apartments", "commercial", "industrial", "retail", "office", "warehouse", "school", "hospital"):
        return (lv or (4 if b == "apartments" else 2)) * 3.0, "flat" if shape in (None, "flat") else "gable"
    if b in ("garage", "garages", "shed", "carport", "hut"):
        return 2.6, "flat" if area < 30 else "gable"
    if b in ("barn", "farm_auxiliary", "stable", "cowshed", "greenhouse"):
        return 4.0, "gable"
    if b in ("church", "cathedral", "chapel"):
        return 9.0, "gable"
    if area > 400 and not lv:
        return 6.0, "flat"
    return (lv or 2) * 2.8, "flat" if shape == "flat" else "gable"
