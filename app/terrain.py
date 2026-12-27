"""Beschutting langs de route uit OpenStreetMap.

Langs de route wordt elke 20 m links en rechts gekeken (op 8, 15, 25, 40 en 60 m
afstand) of daar iets staat dat wind breekt: bos, struikgewas, bebouwing,
bomenrijen, heggen of losse bomen. Daaruit volgen per punt:

- left / right: beschutting aan die kant (0 = open, 1 = volledig dicht). Dichtbij
  telt zwaarder dan veraf.
- rough: hoe 'ruw' de omgeving is (bos en bebouwd gebied remmen de wind
  ook als die recht van voren komt).

Het windmodel (weather.py) gebruikt de kant waar de wind vandaan komt.
"""

from __future__ import annotations

import math

import httpx
import numpy as np

from .route import Route, to_local_xy

OVERPASS = "https://overpass-api.de/api/interpreter"
OFFSETS = np.array([8.0, 15.0, 25.0, 40.0, 60.0])
WEIGHTS = np.array([1.0, 0.85, 0.65, 0.45, 0.3])
STEP = 20.0

# hoe goed iets wind breekt (1 = volledig)
AREA_TAGS = {
    ("landuse", "forest"): 1.0,
    ("natural", "wood"): 1.0,
    ("natural", "scrub"): 0.6,
    ("landuse", "residential"): 0.8,
    ("landuse", "industrial"): 0.7,
    ("landuse", "commercial"): 0.7,
    ("landuse", "retail"): 0.7,
    ("landuse", "orchard"): 0.6,
    ("landuse", "allotments"): 0.4,
    ("leisure", "park"): 0.4,
    ("building", "*"): 1.0,
}
LINE_TAGS = {("natural", "tree_row"): 0.8, ("barrier", "hedge"): 0.6, ("barrier", "wall"): 0.7}
TREE_WEIGHT = 0.5


def fetch_osm(route: Route, radius: int = 75, client: httpx.Client | None = None) -> list:
    """Haalt bij OpenStreetMap op wat wind tegenhoudt (bos, huizen, heggen) en welk wegdek er ligt, tot `radius` meter
    van de route."""
    r = route.resample(80)
    pts = ",".join(f"{la:.5f},{lo:.5f}" for la, lo in zip(r.lat, r.lon))
    a = f"around:{radius},{pts}"
    q = f"""[out:json][timeout:120];
(
 way({a})["landuse"~"^(forest|residential|industrial|commercial|retail|orchard|allotments)$"];
 way({a})["natural"~"^(wood|scrub|tree_row)$"];
 way({a})["leisure"="park"];
 way({a})["building"];
 way({a})["barrier"~"^(hedge|wall)$"];
 relation({a})["landuse"="forest"];
 relation({a})["natural"="wood"];
 node(around:40,{pts})["natural"="tree"];
 way(around:15,{pts})["highway"];
);
out geom;"""
    own = client is None
    client = client or httpx.Client(timeout=180)
    try:
        resp = client.post(OVERPASS, data={"data": q})
        resp.raise_for_status()
        return resp.json().get("elements", [])
    finally:
        if own:
            client.close()


# ------------------------------------------------------------------ wegdek
# oppervlak -> (rolweerstand Crr, trilling 0..1, naam)
SURFACES = {
    "asphalt": (0.0040, 0.0, "asfalt"),
    "chipseal": (0.0055, 0.2, "asfalt (grof)"),
    "concrete": (0.0045, 0.1, "beton"),
    "concrete:plates": (0.0055, 0.3, "betonplaten"),
    "concrete:lanes": (0.0055, 0.3, "betonstroken"),
    "paving_stones": (0.0055, 0.3, "klinkers"),
    "bricks": (0.0065, 0.35, "klinkers"),
    "sett": (0.0100, 0.7, "kasseien"),
    "cobblestone": (0.0130, 0.9, "kasseien"),
    "unhewn_cobblestone": (0.0150, 1.0, "kasseien (ruw)"),
    "compacted": (0.0080, 0.35, "halfverharding"),
    "fine_gravel": (0.0090, 0.4, "fijn grind"),
    "gravel": (0.0120, 0.55, "grind"),
    "pebblestone": (0.0120, 0.55, "grind"),
    "unpaved": (0.0120, 0.5, "onverhard"),
    "dirt": (0.0130, 0.5, "zandpad"),
    "ground": (0.0130, 0.5, "onverhard"),
    "earth": (0.0130, 0.5, "onverhard"),
    "grass": (0.0160, 0.6, "gras"),
    "sand": (0.0200, 0.5, "zand"),
    "wood": (0.0060, 0.3, "hout"),
    "metal": (0.0050, 0.2, "metaal"),
    "paved": (0.0045, 0.05, "verhard"),
}
DEFAULT_BY_HIGHWAY = {
    "track": "compacted",
    "path": "unpaved",
    "bridleway": "dirt",
    "footway": "paving_stones",
    "pedestrian": "paving_stones",
    "steps": "paving_stones",
}
SMOOTHNESS = {
    "excellent": (0.92, 0.0),
    "good": (1.0, 0.0),
    "intermediate": (1.15, 0.1),
    "bad": (1.35, 0.25),
    "very_bad": (1.6, 0.4),
    "horrible": (2.0, 0.6),
    "very_horrible": (2.4, 0.8),
}


def surface_of(tags: dict):
    surf = tags.get("surface") or DEFAULT_BY_HIGHWAY.get(tags.get("highway"), "asphalt")
    crr, rough, label = SURFACES.get(surf, SURFACES["asphalt"])
    k, extra = SMOOTHNESS.get(tags.get("smoothness"), (1.0, 0.0))
    return crr * k, min(1.0, rough + extra), label


def compute_surface(route: Route, elements: list) -> dict:
    """Wegdek per STEP meter: rolweerstand, trilling en naam, van de dichtstbijzijnde weg binnen 12 meter. Onbekend is
    asfalt."""
    r = route.resample(STEP)
    lat0, lon0 = float(r.lat[0]), float(r.lon[0])
    rx, ry = to_local_xy(r.lat, r.lon, lat0, lon0)
    best = np.full(len(rx), 12.0)  # max 12 m van de weg
    crr = np.full(len(rx), SURFACES["asphalt"][0])
    rough = np.zeros(len(rx))
    label = ["asfalt"] * len(rx)
    for el in elements:
        tags = el.get("tags", {})
        if el.get("type") != "way" or "highway" not in tags or "geometry" not in el:
            continue
        g = el["geometry"]
        line = np.stack(to_local_xy([p["lat"] for p in g], [p["lon"] for p in g], lat0, lon0), 1)
        if len(line) < 2:
            continue
        xmin, ymin = line.min(0) - 12
        xmax, ymax = line.max(0) + 12
        cand = np.where((rx >= xmin) & (rx <= xmax) & (ry >= ymin) & (ry <= ymax))[0]
        if not len(cand):
            continue
        d = _dist_to_polyline(rx[cand], ry[cand], line)
        c, ro, lb = surface_of(tags)
        for i, di in zip(cand, d):
            if di < best[i]:
                best[i] = di
                crr[i] = c
                rough[i] = ro
                label[i] = lb
    return {"step": STEP, "crr": np.round(crr, 4).tolist(), "rough": np.round(rough, 2).tolist(), "label": label}


class Surface:
    """Het wegdek langs de route, op te vragen per afstand. Zonder gegevens is alles asfalt."""

    def __init__(self, data: dict | None):
        self.data = data

    def at(self, d: float):
        if not self.data:
            return SURFACES["asphalt"][0], 0.0, "asfalt"
        i = int(min(len(self.data["crr"]) - 1, max(0, round(d / self.data["step"]))))
        return self.data["crr"][i], self.data["rough"][i], self.data["label"][i]

    def summary(self) -> dict:
        if not self.data:
            return {}
        out = {}
        for lb in self.data["label"]:
            out[lb] = out.get(lb, 0) + self.data["step"]
        return {k: round(v / 1000, 1) for k, v in sorted(out.items(), key=lambda x: -x[1])}


def _kind(tags: dict):
    """Wat voor windscherm is dit in OpenStreetMap: vlak, lijn of losse boom, en hoeveel houdt het tegen (0 tot 1)?"""
    for (k, v), w in AREA_TAGS.items():
        if k in tags and (v == "*" or tags[k] == v):
            return "area", w
    for (k, v), w in LINE_TAGS.items():
        if tags.get(k) == v:
            return "line", w
    if tags.get("natural") == "tree":
        return "tree", TREE_WEIGHT
    return None, 0


def _points_in_poly(px, py, poly):
    """Ray casting, vectorized over punten."""
    x, y = poly[:, 0], poly[:, 1]
    inside = np.zeros(len(px), bool)
    j = len(poly) - 1
    for i in range(len(poly)):
        cond = ((y[i] > py) != (y[j] > py)) & (px < (x[j] - x[i]) * (py - y[i]) / (y[j] - y[i] + 1e-12) + x[i])
        inside ^= cond
        j = i
    return inside


def _dist_to_polyline(px, py, line):
    """Kortste afstand (m) van elk punt tot een lijn."""
    best = np.full(len(px), np.inf)
    for (x0, y0), (x1, y1) in zip(line[:-1], line[1:]):
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy + 1e-12
        t = np.clip(((px - x0) * dx + (py - y0) * dy) / L2, 0, 1)
        d = np.hypot(px - (x0 + t * dx), py - (y0 + t * dy))
        best = np.minimum(best, d)
    return best


def compute_shelter(route: Route, elements: list) -> dict:
    """Hoe beschut is de weg links en rechts, en hoe ruw is de omgeving? We leggen op vaste afstanden punten naast de
    weg en kijken of daar iets staat; dichtbij telt zwaarder. Resultaat per STEP meter, gladgestreken over 60 meter: één
    gat in een bomenrij is nog geen open veld."""
    r = route.resample(STEP)
    lat0, lon0 = float(r.lat[0]), float(r.lon[0])
    rx, ry = to_local_xy(r.lat, r.lon, lat0, lon0)
    hd = np.radians(r.heading)
    # rechts van de rijrichting: kompas +90°; in xy (x=oost, y=noord): (cos h, -sin h)
    rxn, ryn = np.cos(hd), -np.sin(hd)
    n, k = len(rx), len(OFFSETS)
    # monsterpunten [punt, kant(0=links,1=rechts), offset]
    sx = np.empty((n, 2, k))
    sy = np.empty((n, 2, k))
    for side, sgn in ((0, -1), (1, 1)):
        sx[:, side, :] = rx[:, None] + sgn * rxn[:, None] * OFFSETS[None, :]
        sy[:, side, :] = ry[:, None] + sgn * ryn[:, None] * OFFSETS[None, :]
    fx, fy = sx.ravel(), sy.ravel()
    block = np.zeros(len(fx))  # beste windbreking per monsterpunt
    rough = np.zeros(len(fx))  # alleen vlakken (bos/bebouwing) voor ruwheid

    def geom(el):
        if el["type"] == "way" and "geometry" in el:
            g = el["geometry"]
            return [np.stack(to_local_xy([p["lat"] for p in g], [p["lon"] for p in g], lat0, lon0), 1)]
        if el["type"] == "relation":
            out = []
            for m in el.get("members", []):
                if m.get("role") == "outer" and "geometry" in m:
                    g = m["geometry"]
                    out.append(np.stack(to_local_xy([p["lat"] for p in g], [p["lon"] for p in g], lat0, lon0), 1))
            return out
        return []

    for el in elements:
        kind, w = _kind(el.get("tags", {}))
        if not kind:
            continue
        if kind == "tree":
            tx, ty = to_local_xy(el["lat"], el["lon"], lat0, lon0)
            near = np.hypot(fx - tx, fy - ty) < 6
            block[near] = np.maximum(block[near], w)
            continue
        for g in geom(el):
            if len(g) < 2:
                continue
            xmin, ymin = g.min(0) - 8
            xmax, ymax = g.max(0) + 8
            cand = np.where((fx >= xmin) & (fx <= xmax) & (fy >= ymin) & (fy <= ymax))[0]
            if not len(cand):
                continue
            if kind == "area" and len(g) >= 3:
                ins = _points_in_poly(fx[cand], fy[cand], g)
                idx = cand[ins]
                block[idx] = np.maximum(block[idx], w)
                if "building" not in el.get("tags", {}):
                    rough[idx] = np.maximum(rough[idx], w)
                else:  # losse gebouwen tellen half mee voor ruwheid
                    rough[idx] = np.maximum(rough[idx], 0.5)
            else:
                d = _dist_to_polyline(fx[cand], fy[cand], g)
                idx = cand[d < 5]
                block[idx] = np.maximum(block[idx], w)
    block = block.reshape(n, 2, k)
    rough = rough.reshape(n, 2, k)
    side = (block * WEIGHTS).sum(-1) / WEIGHTS.sum()
    # gladstrijken over ~60 m (een gat in de bomenrij van 20 m geeft niet meteen volle wind)
    ker = np.ones(3) / 3
    left = np.convolve(side[:, 0], ker, mode="same")
    right = np.convolve(side[:, 1], ker, mode="same")
    rg = np.convolve(rough.mean(axis=(1, 2)), ker, mode="same")
    return {
        "step": STEP,
        "left": np.round(left, 3).tolist(),
        "right": np.round(right, 3).tolist(),
        "rough": np.round(rg, 3).tolist(),
        "source": "OpenStreetMap",
    }


class Shelter:
    """De beschutting langs de route, op te vragen per afstand: (links, rechts, ruwheid). Zonder gegevens is alles
    open."""

    def __init__(self, data: dict | None):
        self.data = data

    def at(self, d: float):
        if not self.data:
            return 0.0, 0.0, 0.0
        i = int(min(len(self.data["left"]) - 1, max(0, round(d / self.data["step"]))))
        return self.data["left"][i], self.data["right"][i], self.data["rough"][i]


def exposure(rel_deg: float, left: float, right: float, rough: float) -> float:
    """Fractie van de 10 m-wind die je op de fiets (≈1,2 m) voelt.

    - Open terrein: logaritmisch windprofiel met ruwheid z0=0,03 m geeft 0,64.
    - Ruwe omgeving (bos, bebouwing) remt de wind ook frontaal tot ~0,35.
    - Obstakels aan de kant waar de wind vandaan komt breken het dwarse deel extra.
    """
    open_f = math.log(1.2 / 0.03) / math.log(10 / 0.03)
    f = open_f * (1 - 0.45 * rough)
    rel = math.radians(rel_deg)
    windward = right if math.sin(rel) > 0 else left  # rel 0..180 = wind van rechts
    f *= 1 - 0.65 * windward * abs(math.sin(rel))
    return max(f, 0.08)


def describe(rel_deg: float, left: float, right: float, rough: float) -> str:
    """De beschutting in gewone woorden, voor op het scherm. `rel_deg` = windrichting ten opzichte van de
    rijrichting."""
    windward = right if math.sin(math.radians(rel_deg)) > 0 else left
    if rough > 0.6:
        return "beschut (bos/bebouwing)"
    if windward > 0.45 and abs(math.sin(math.radians(rel_deg))) > 0.4:
        return "beschut aan windzijde"
    if rough < 0.15 and windward < 0.15:
        return "open terrein"
    return "deels beschut"
