"""OpenStreetMap-gegevens voor de 3D-wereld: gebouwen, landgebruik, water, wegen, bomen, heggen, lantaarnpalen."""

from __future__ import annotations

import httpx

from app.route import Route

from .functies import QUERY
from .omgeving import QUERY as QUERY2

OVERPASS = "https://overpass-api.de/api/interpreter"  # (eerste van MIRRORS)
UA = {"User-Agent": "Garagefiets3D/1.0 (persoonlijke fietsapp)"}


MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]
PIECE = 6000.0  # m route per aanvraag: kleine vragen lukken ook als de server druk is


def _query(pts: str, radius: int) -> str:
    a = f"around:{radius},{pts}"
    extra = (QUERY + QUERY2).replace("{a}", a)  # winkels, scholen (functies.py), monumenten, spoor... (omgeving.py)
    return f"""[out:json][timeout:180][maxsize:536870912];
(
 way({a})["building"];
 relation({a})["building"];
 way({a})["landuse"];
 relation({a})["landuse"];
 way({a})["natural"~"^(wood|scrub|water|heath|grassland|sand|beach|wetland|tree_row)$"];
 relation({a})["natural"~"^(wood|water|scrub|heath)$"];
 way({a})["leisure"~"^(park|garden|pitch|golf_course)$"];
 way({a})["waterway"~"^(river|canal|stream|ditch|riverbank)$"];
 way({a})["highway"];
 way({a})["barrier"~"^(hedge|fence|wall|guard_rail|retaining_wall)$"];
 way({a})["railway"="rail"];
 node({a})["natural"="tree"];
 node({a})["highway"~"^(street_lamp|traffic_signals|crossing|bus_stop)$"];
 node({a})["traffic_calming"~"^(bump|hump|table|cushion)$"];
 node({a})["place"~"^(city|town|village|hamlet|suburb|neighbourhood)$"];
 node({a})["amenity"~"^(bench|waste_basket|post_box|bicycle_parking)$"];
 node({a})["leisure"="picnic_table"];
{extra});
out geom;"""


def fetch_corridor(
    route: Route, radius: int = 300, client: httpx.Client | None = None, progress=None, cache=None, sleep=None
) -> list:
    """OSM rond de route, in stukken van 6 km. Bij een drukke of haperende server (429/502/503/504, time-out)
    wacht hij even en probeert hij een andere Overpass-server. Het resultaat wordt bewaard (cache): opnieuw
    bouwen hoeft het niet opnieuw op te halen."""
    import hashlib
    import json
    import time as _t

    sleep = sleep or _t.sleep
    r = route.resample(120)
    # sleutel: grof (lengte, begin, eind, middenpunt) zodat een fijner hoogteprofiel de cache niet ongeldig maakt
    mid = len(r.lat) // 2
    # "eu4" = wat _query ophaalt; ophogen als daar iets bij komt, dan haalt opnieuw bouwen de kaart vers op
    key, *vorige = (
        hashlib.sha1(
            f"{v}|{radius}|{round(route.length, -1)}|{r.lat[0]:.4f},{r.lon[0]:.4f}|{r.lat[-1]:.4f},{r.lon[-1]:.4f}|"
            f"{r.lat[mid]:.3f},{r.lon[mid]:.3f}".encode()
        ).hexdigest()[:16]
        for v in ("eu4", "eu3", "eu2")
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
    own = client is None
    client = client or httpx.Client(timeout=240)
    n = len(r.lat)
    per = max(2, int(PIECE / 120))
    pieces = [(i, min(n, i + per + 1)) for i in range(0, n - 1, per)]
    seen, out = set(), []
    mirror = 0
    try:
        for pi, (i0, i1) in enumerate(pieces):
            if progress:
                progress(pi, len(pieces))
            pts = ",".join(f"{la:.5f},{lo:.5f}" for la, lo in zip(r.lat[i0:i1], r.lon[i0:i1]))
            q = _query(pts, radius)
            last = None
            for attempt in range(10):
                url = MIRRORS[mirror % len(MIRRORS)]
                try:
                    resp = client.post(url, data={"data": q}, headers=UA)
                    if resp.status_code in (429, 502, 503, 504):
                        raise httpx.HTTPStatusError(f"{resp.status_code}", request=resp.request, response=resp)
                    resp.raise_for_status()
                    els = resp.json().get("elements", [])
                    break
                except (httpx.HTTPError, ValueError) as e:
                    last = e
                    mirror += 1  # volgende server
                    sleep(min(60, 5 * (attempt + 1)))
            else:
                if oud is not None:
                    print(
                        "Overpass onbereikbaar: ik gebruik de eerder opgehaalde kaart (zonder nieuwere soorten gebouwen en voorwerpen)"
                    )
                    return oud
                raise RuntimeError(f"OpenStreetMap (Overpass) is nu overbelast, probeer het later opnieuw: {last}")
            for el in els:
                k = (el.get("type"), el.get("id"))
                if el.get("id") is None or k not in seen:
                    seen.add(k)
                    out.append(el)
        if progress:
            progress(len(pieces), len(pieces))
    finally:
        if own:
            client.close()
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
    own = client is None
    client = client or httpx.Client(timeout=90)
    try:
        last = None
        for url in MIRRORS:
            try:
                resp = client.post(url, data={"data": q}, headers=UA)
                resp.raise_for_status()
                els = resp.json().get("elements", [])
                break
            except (httpx.HTTPError, ValueError) as e:
                last = e
        else:
            raise RuntimeError(f"Plaatsnamen ophalen mislukt: {last}")
    finally:
        if own:
            client.close()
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
SETTS = ("paving_stones", "bricks", "sett", "cobblestone", "unhewn_cobblestone", "grass_paver")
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
        col = (0.50, 0.40, 0.36)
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
