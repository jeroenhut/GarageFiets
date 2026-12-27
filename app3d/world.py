"""Wereldbouwer: maakt van een route een 3D-wereld in tegels van 500 x 500 m.

Lagen:
1. Terrein uit het hoogtemodel, met een vlak wegbed langs de route en kleuren uit het landgebruik (OSM).
2. Wegen als linten, gebouwen met opgemeten daken of een kap uit het bouwboek.
3. Bomen, heggen en objecten als 'instances' (één model, duizenden keren getekend: snel op de laptop).
4. Optioneel: verrijking uit eigen straatbeelden (app3d.bronnen): groen, gevel- en wegkleur per zijkant,
   extra bomen/heggen, palen en borden.

Uitvoer: world.json + tiles/<tile>.glb + tiles/<tile>.json in de bibliotheek.
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter1d, median_filter
from scipy.spatial import cKDTree

from app.route import R_EARTH, Route, to_local_xy

from . import (
    bijzonder,
    bouwboek,
    bouwdelen,
    bouwstijl,
    bronnen,
    europa,
    functies,
    gevels,
    herhaling,
    kappen,
    karakter,
    klok,
    omgeving,
    osm3d,
    pandvorm,
    reling,
    rijen,
    straatdelen,
    tuinen,
    velden,
    vloeiend,
    woodland,
)
from .ploeg import Ploeg
from .grond import BEREIK, DIEP, Grond, Weglijn, kleuren as grond_kleuren, tegel as grond_tegel, terrassen
from .straatvlak import KADE_LIFT
from .zijwegen import STREETS, SURFACES, SideRoads, surface_of
from .glb import optimize_meshes, flat_normals, write_glb

CELL = 5.0  # rasterresolutie terrein (m)
CORRIDOR = 300.0  # breedte van de wereld aan weerszijden van de route (m)
TILE = 500.0  # tegelgrootte (m)
STEP = 2.0  # routepunten (m)

FACADES = [
    (0.55, 0.30, 0.24),
    (0.62, 0.38, 0.28),
    (0.72, 0.60, 0.42),
    (0.86, 0.84, 0.80),
    (0.48, 0.27, 0.22),
    (0.66, 0.64, 0.60),
    (0.40, 0.36, 0.34),
]
ROOFS = [(0.50, 0.24, 0.18), (0.23, 0.23, 0.25), (0.33, 0.31, 0.30), (0.44, 0.20, 0.15), (0.28, 0.28, 0.30)]
ROOFS_MED = [
    (0.62, 0.30, 0.20),
    (0.55, 0.26, 0.18),
    (0.68, 0.38, 0.25),
    (0.50, 0.24, 0.18),
    (0.40, 0.38, 0.36),
]  # terracotta


def roof_from_ortho(image, poly):
    """Median RGB of the visible roof interior. Work only inside this building's crop."""
    x, y, w, h = cv2.boundingRect(poly)
    u, v = max(0, x), max(0, y)
    end_x, end_y = min(image.shape[1], x + w), min(image.shape[0], y + h)
    if end_x - u < 4 or end_y - v < 4:
        return None
    mask = np.zeros((end_y - v, end_x - u), np.uint8)
    cv2.fillPoly(mask, [poly - np.array([u, v], np.int32)], 1)
    mask = cv2.erode(mask, np.ones((3, 3), np.uint8), borderType=cv2.BORDER_CONSTANT, borderValue=0)
    pixels = image[v:end_y, u:end_x][mask > 0].astype(np.int16)
    if len(pixels) < 13:
        return None
    b, g, r = pixels.T
    canopy = (g > r + 12) & (g > b + 10) & (2 * g > r + b + 36)
    good = ~canopy & (pixels.max(1) > 30) & (pixels.min(1) < 246)
    if good.sum() < max(13, 0.45 * len(pixels)):
        return None
    return np.median(pixels[good], axis=0)[::-1] / 255.0


def _app_version() -> str:
    try:
        return (Path(__file__).resolve().parents[1] / "VERSION").read_text().strip()
    except OSError:
        return "?"


def _smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Frame:
    """Lokaal assenstelsel: x = oost, z = -noord (three.js), meters vanaf het routebegin."""

    def __init__(self, lat0, lon0):
        self.lat0, self.lon0 = lat0, lon0

    def xz(self, lat, lon):
        x, y = to_local_xy(lat, lon, self.lat0, self.lon0)
        return np.asarray(x), -np.asarray(y)

    def latlon(self, x, z):
        lat = self.lat0 + np.degrees(-np.asarray(z) / R_EARTH)
        lon = self.lon0 + np.degrees(np.asarray(x) / (R_EARTH * math.cos(math.radians(self.lat0))))
        return lat, lon


def _bebouwde_kom(rx, rz, n, huizen) -> list[int]:
    """Per 20 m: staan er hier huizen dicht langs de weg? Eén los huis aan een bergweg is geen bebouwde kom."""
    if not len(huizen):
        return [0] * n
    b = cKDTree(huizen)
    u = [int(len(b.query_ball_point([rx[i], rz[i]], 30)) >= 5) for i in np.minimum(len(rx) - 1, np.arange(n) * 10)]
    return [1 if u[k] or (0 < k < n - 1 and u[k - 1] and u[k + 1]) else 0 for k in range(n)]


def gewoon(v):
    """Voor json: een getal of rij uit numpy als gewoon getal. Eén vergeten int() hoort geen bouw van minuten te kosten."""
    if isinstance(v, (np.generic, np.ndarray)):
        return v.tolist()
    raise TypeError(f"{type(v).__name__} kan niet in json")


def _laagste(H, mask):
    """Laagste hoogte binnen 20 m per rasterpunt; NaN waar geen gedetailleerd terrein is."""
    from scipy.ndimage import minimum_filter

    laag = minimum_filter(np.where(mask, H, np.inf), size=9)
    return np.where(mask & np.isfinite(laag), laag, np.nan)


def _straal(kind, rest):
    """Hoe ver steekt het lage blad van een struik of spar uit (m)? Zo ver blijft hij van de weg af. Naar de maten van bomen.js:
    bij een spar hangen de breedste takken onderaan, dus daar is dat bijna de halve kroon (tot 15.4: 2 m, half op de weg)."""
    maat = float(rest[0]) if rest else 1.0
    return KROON.get(kind, 0.0) * maat


KROON = {
    "bush": 2.1,
    "eu_hazel": 1.6,
    "conifer": 3.6,
    "eu_spruce": 3.6,
    "eu_fir": 3.6,
    "eu_apple": 2.4,
    "eu_meidoorn": 2.4,
    **dict.fromkeys(("bd_knotwilg", "bd_knotpopulier", "bd_leilinde", "bd_treurwilg", "bd_els"), 1.6),
    **dict.fromkeys(("bd_kastanje", "bd_walnoot", "bd_sierkers", "bd_peer", "bd_pruim"), 2.4),
    "bd_druiven": 1.65,
    "bd_voren": 3.48,
    "bd_aardappels": 3.48,
}


def _dichtheid(rx, rz, n, huizen) -> list[float]:
    """Per 20 m: hoe stads is het hier? Geteld aan de huizen binnen 90 m."""
    if not len(huizen):
        return [0.0] * n
    b = cKDTree(huizen)
    p = np.minimum(len(rx) - 1, np.arange(n) * 10)
    k = np.array([len(q) for q in b.query_ball_point(np.stack([rx[p], rz[p]], 1), 90.0)], float)
    return np.round(np.clip(gaussian_filter1d(k, 2.0, mode="nearest") / 70, 0, 1), 2).tolist()


def _let_op(R, wat, stap, maximaal=26):
    """Plekken waar een controleronde moet kijken (web3d/controle.js): [{d, wat, kant}]. wat: [(naam, plek (x, z), tot hoe ver
    van de route), ...]. Per soort hooguit vier, verspreid over de route."""
    from scipy.spatial import cKDTree

    boom, per = cKDTree(R), {}
    for naam, p, ver in wat:
        d, i = boom.query(p)
        if d > ver:
            continue
        j = min(len(R) - 1, i + 2)
        t = R[j] - R[max(0, i - 2)]
        kant = 0 if d < 6 else 1 if t[0] * (p[1] - R[i][1]) - t[1] * (p[0] - R[i][0]) > 0 else -1
        rij = per.setdefault(naam, [])
        if len(rij) < 4 and all(abs(q["d"] - i * stap) > 400 for q in rij):
            rij.append(dict(d=round(float(i * stap), 1), wat=naam, kant=kant))
    uit = [q for k in range(4) for rij in per.values() for q in rij[k : k + 1]]
    return sorted(uit[:maximaal], key=lambda q: q["d"])


def _bij(tegel, uit):
    """Driehoeken van een buildings.Out bij een tegel zetten."""
    for mat, delen in uit.d.items():
        if len(delen[0]):
            for lijst, v in zip(tegel["b"].setdefault(mat, ([], [], [])), delen):
                lijst.append(np.array(v))


def build_world(route: Route, out_dir: Path, **opties) -> dict:
    """Bouw de 3D-wereld van een route in out_dir. Zie _build_world voor de opties."""
    with Ploeg() as ploeg:
        return _build_world(route, out_dir, ploeg=ploeg, **opties)


def _build_world(
    route: Route,
    out_dir: Path,
    *,
    ploeg: Ploeg,
    dem,
    elements: list,
    side_samples: list | None = None,
    progress=None,
    seed: int = 7,
    far_dem=None,
    ortho=None,
    use_library=True,
    gebouwen: list | None = None,
) -> dict:
    """Bouw de 3D-wereld van een route in out_dir (world.json, tiles/, far.glb).

    dem: hoogtemodel (DEM), elements: OpenStreetMap-elementen rond de route (osm3d.fetch_corridor),
    side_samples: extra waarnemingen links/rechts van de weg [{'d': afstand, 'left': {...}, 'right': {...}}]
    (komen ook uit eigen straatbeelden in bibliotheek/straatbeelden), far_dem/ortho: verre omgeving en luchtfoto's,
    gebouwen: echte gebouwen uit gebouwdata.verzamel (vorm of hoogte; zie dakvorm.py)."""
    rng = np.random.default_rng(seed)
    prog = progress or (lambda stage, f: None)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "tiles").mkdir(exist_ok=True)
    from app.route import remove_backtracks

    if not getattr(route, "vast", False):  # een bouwroute van een trainingsgebied (gebied.py) klopt al precies
        route = remove_backtracks(route)  # GPS-heen-en-weertjes van een paar meter vouwen de weg dubbel
    rt = route.resample(STEP)
    rt.dist = np.minimum(np.arange(len(rt.lat)) * STEP, route.length)
    rt.dist[-1] = route.length
    # Interpolate the already smoothed GPX once, in true route distance.
    rt.ele = np.interp(rt.dist, route.dist, route.ele)
    from .profiel import report

    F = Frame(float(rt.lat[0]), float(rt.lon[0]))
    rx, rz = F.xz(rt.lat, rt.lon)
    # bochten rond in plaats van hoekig; bij een trainingsgebied blijven de kruispunten op hun plek (elke rit slaat er anders af)
    rx, rz = vloeiend.route(rx, rz, STEP, straal=3.0 if getattr(route, "vast", False) else 9.0)
    k0, k1 = np.maximum(np.arange(len(rx)) - 2, 0), np.minimum(np.arange(len(rx)) + 2, len(rx) - 1)
    rt.heading = np.degrees(np.arctan2(rx[k1] - rx[k0], -(rz[k1] - rz[k0]))) % 360
    from app import config as _cfg
    from .elevation import LocalDTM, structures

    lib = _cfg.library() if use_library else out_dir / '__demo__'
    tree_r = cKDTree(np.stack([rx, rz], 1))
    local_photos = bronnen.photos(lib / 'straatbeelden', F, tree_r, rt)
    has_photos = bool(side_samples) or bool(local_photos)
    side_samples = list(side_samples or []) + local_photos
    mapped = bronnen.vector_tiles(lib / 'kaartobjecten', F, tree_r)
    heights = bronnen.Buildings(lib / 'gebouwen', F)
    dtm = LocalDTM(lib / 'dem')
    kit = europa.Kit(rt, side_samples)
    parcels = velden.Parcels(kit)
    landtags = {}
    tree_tags = []
    n_r = len(rx)

    # --- hoogte: weg volgt het (gladde) routeprofiel, afgestemd op het hoogtemodel
    prog("hoogtemodel", 0.02)
    dem_r = dem.sample(rt.lat, rt.lon)
    if dtm.files:
        measured = dtm.sample(rt.lat, rt.lon)
        dem_r = np.where(np.isfinite(measured), measured, dem_r)
    bias = float(np.median(dem_r - rt.ele))
    road_y_abs = rt.ele + bias
    omit = herhaling.dubbel(rx, rz)  # al eerder gereden: niet nog eens tekenen
    road_y_abs = herhaling.gelijk(rx, rz, road_y_abs, omit)
    rt.ele = road_y_abs - bias
    Y0 = float(road_y_abs[0])
    road_y = road_y_abs - Y0

    # --- OSM indelen
    prog("OpenStreetMap verwerken", 0.08)
    ways = {"buildings": [], "land": [], "roads": [], "hedges": [], "rows": [], "fences": [], "walls": [], "rails": []}
    nodes = {
        "trees": [],
        "lamps": [],
        "benches": [],
        "bins": [],
        "signals": [],
        "crossings": [],
        "bumps": [],
        "places": [],
    }

    def geoms(el):
        if el.get("type") == "way" and "geometry" in el:
            return [el["geometry"]]
        if el.get("type") == "relation":
            return [m["geometry"] for m in el.get("members", []) if m.get("role") == "outer" and "geometry" in m]
        return []

    ways["buildings"] = pandvorm.kaart(elements, F)
    catalog_nodes = []
    erfgrenzen = {}
    railtypen = {}
    node_rules = [
        rule['osm_match'] for rule in kit.catalog.assets if rule['placement'] == 'node' and rule.get('osm_match')
    ]
    for el in elements:
        t = el.get("tags", {})
        if el.get("type") == "node":
            p = (el["lat"], el["lon"])
            bord = straatdelen.bord(t, lambda la=el['lat'], lo=el['lon']: europa.land(la, lo))
            dienst = straatdelen.voorziening(t)
            if bord or dienst:
                catalog_nodes.append(
                    dict(kind=('bd_bord_' + bord if bord else 'bd_' + dienst), lat=p[0], lon=p[1], tags=t)
                )
            if not (bord or dienst) and any(t.get(k) in wanted for rule in node_rules for k, wanted in rule.items()):
                catalog_nodes.append(dict(kind='catalog', lat=p[0], lon=p[1], tags=t, id=el.get('id', p)))
            elif t.get("natural") == "tree":
                nodes["trees"].append(p)
                tree_tags.append(t)
            elif t.get("highway") == "street_lamp":
                nodes["lamps"].append(p)
            elif t.get("highway") == "traffic_signals":
                nodes["signals"].append(p)
            elif t.get("highway") == "crossing" and t.get("crossing") not in ("unmarked", "no"):
                nodes["crossings"].append(p)
            elif t.get("traffic_calming"):
                nodes["bumps"].append(p)
            elif t.get("place") and t.get("name"):
                nodes["places"].append((p[0], p[1], t["name"], t["place"]))
            elif t.get("amenity") == "bench":
                nodes["benches"].append(p)
            elif t.get("amenity") == "waste_basket":
                nodes["bins"].append(p)
            continue
        if "building" in t or "building:part" in t:
            continue
        for g in geoms(el):
            la = np.array([q["lat"] for q in g])
            lo = np.array([q["lon"] for q in g])
            x, z = F.xz(la, lo)
            pts = np.stack([x, z], 1)
            if "highway" in t and t.get("area") != "yes":
                ways["roads"].append((pts, t))
            elif t.get("barrier") == "hedge":
                ways["hedges"].append(pts)
            elif t.get("barrier") in ("wall", "retaining_wall"):
                ways["walls"].append(pts)
                erfgrenzen[id(pts)] = straatdelen.grens(t, el.get("id", 0))
            elif t.get("barrier") == "guard_rail":
                ways["rails"].append(pts)
                railtypen[id(pts)] = reling.railtype(t)
            elif t.get("barrier") == "fence":
                ways["fences"].append(pts)
                erfgrenzen[id(pts)] = straatdelen.grens(t, el.get("id", 0))
            elif t.get("natural") == "tree_row":
                ways["rows"].append(pts)
            elif t.get("railway") == "rail":
                ways["land"].append((pts, "rail", True))
            else:
                c = osm3d.land_class(t)
                if c:
                    landtags[id(pts)] = (t, el.get("id", 0))
                    ways["land"].append((pts, c, t.get("waterway") in ("river", "canal", "stream", "ditch")))
                elif t.get("waterway") in ("river", "canal"):
                    ways["land"].append((pts, "water", True))
                elif t.get("waterway") in ("stream", "ditch"):
                    # beekjes en sloten: in het echt vaak onzichtbaar onder struiken; geen blauwe strepen over de helling
                    ways["land"].append((pts, "scrub", True))

    # --- hoofdweg: breedte/kleur per 20 m uit de dichtstbijzijnde OSM-weg (+ wegkleur uit straatbeelden)
    seg_n = int(math.ceil(rt.length / 20)) + 1
    road_w = np.full(seg_n, 5.0)
    road_c = np.tile(np.array([0.26, 0.27, 0.29]), (seg_n, 1))
    road_mark = np.zeros(seg_n, int)
    road_lit = [None] * seg_n  # straatverlichting volgens de kaart
    road_naam = [''] * seg_n  # straatnaam, voor de naam van een klim in het dashboard
    road_lane = np.zeros(seg_n, int)  # fietsstrook: 1 rechts, 2 links, 3 beide
    road_hw = ["unclassified"] * seg_n  # wegsoort: bepaalt stoep, verkeer en drukte
    if ways["roads"]:
        allp, info, adir = [], [], []
        for k, (pts, t) in enumerate(ways["roads"]):
            for a, b in zip(pts[:-1], pts[1:]):
                Lab = float(np.hypot(*(b - a)))
                L = max(1, int(Lab // 4))
                for s in np.linspace(0, 1, L, endpoint=False):
                    allp.append(a + (b - a) * s)
                    info.append(k)
                    adir.append((b - a) / max(Lab, 1e-6))
        adir = np.array(adir)
        kd = cKDTree(np.array(allp))
        sx, sz = rx[::10][:seg_n], rz[::10][:seg_n]
        # De weg die in dezelfde richting loopt gaat voor de dichtstbijzijnde: anders neemt de route bij elke
        # zijweg even de breedte, kleur en belijning van die zijweg over (versmalling en knik in de kantstreep).
        dd, ii = kd.query(np.stack([sx, sz], 1), k=min(24, len(allp)))
        dd, ii = dd.reshape(len(sx), -1), ii.reshape(len(sx), -1)
        hd_ = np.radians(rt.heading[::10][:seg_n])
        cos_ = np.abs((adir[ii] * np.stack([np.sin(hd_), -np.cos(hd_)], 1)[:, None]).sum(2))
        pick = np.argmin(dd + np.where(cos_ < 0.8, 8.0, 0.0), axis=1)
        dd, ii = np.take_along_axis(dd, pick[:, None], 1)[:, 0], np.take_along_axis(ii, pick[:, None], 1)[:, 0]
        for s, (d, i) in enumerate(zip(dd, ii)):
            if d < 10:
                t = ways["roads"][info[i]][1]
                w, c = osm3d.road_style(t)
                road_naam[s] = t.get('name', '')
                road_lit[s] = t.get('lit')
                road_w[s], road_c[s] = max(2.5, w), c
                hw = t.get("highway", "")
                mee = float(adir[i] @ [math.sin(hd_[s]), -math.cos(hd_[s])]) > 0
                road_lane[s] = functies.fietsstrook(t, mee) if w >= 4.6 else 0
                road_hw[s] = hw.replace("_link", "")
                road_mark[s] = (
                    0
                    if surface_of(t) != "roads"  # klinkers en grind: geen strepen
                    else 2
                    if hw in ("primary", "secondary", "trunk")
                    else (1 if hw in ("tertiary", "unclassified") and w >= 5.5 else 0)
                )
        for s in range(len(sx), seg_n):  # laatste stukje korter dan 20 m
            road_w[s], road_c[s], road_mark[s] = road_w[s - 1], road_c[s - 1], road_mark[s - 1]
            road_lane[s], road_hw[s] = road_lane[s - 1], road_hw[s - 1]
    side_left = side_right = None
    if side_samples:
        sd = kit.sd
        side_samples = kit.samples
        segd = np.arange(seg_n) * 20.0
        idx = np.clip(np.searchsorted(sd, segd), 0, len(sd) - 1)
        prev = np.maximum(0, idx - 1)
        idx = np.where(abs(sd[prev] - segd) < abs(sd[idx] - segd), prev, idx)
        side_left = [kit.observe(d, 'left') for d in segd]
        side_right = [kit.observe(d, 'right') for d in segd]
        for s, i in enumerate(idx):
            rc = side_samples[i].get("road")
            if rc and abs(sd[i] - segd[s]) < 60:
                r, g, b = rc
                if r > g + 0.1 and r > b + 0.1:  # rood asfalt (fietspad) gezien
                    road_c[s] = (0.55, 0.23, 0.21)
                else:  # echte tint van het wegdek, iets naar het OSM-standaard getrokken
                    road_c[s] = 0.5 * road_c[s] + 0.5 * np.clip(np.array(rc) * 0.9, 0.12, 0.7)
    rw_pt = np.repeat(road_w, 10)[:n_r]
    if len(rw_pt) < n_r:
        rw_pt = np.concatenate([rw_pt, np.full(n_r - len(rw_pt), road_w[-1])])
    # één afwijkend stukje van 20 m is een fout in de kaart; echte versmallingen gaan geleidelijk
    rw_pt = gaussian_filter1d(median_filter(rw_pt, 21, mode="nearest"), 4.0, mode="nearest")

    # --- terreinraster
    prog("terrein", 0.2)
    xmin, xmax = rx.min() - CORRIDOR - CELL, rx.max() + CORRIDOR + CELL
    zmin, zmax = rz.min() - CORRIDOR - CELL, rz.max() + CORRIDOR + CELL
    xs = np.arange(xmin, xmax + CELL, CELL)
    zs = np.arange(zmin, zmax + CELL, CELL)
    GX, GZ = np.meshgrid(xs, zs)
    dist = np.full(GX.shape, np.inf, np.float32)
    nidx = np.zeros(GX.shape, np.int32)
    flat = np.stack([GX.ravel(), GZ.ravel()], 1)
    for a in range(0, len(flat), 500_000):
        d, i = tree_r.query(flat[a : a + 500_000], distance_upper_bound=CORRIDOR + 3 * CELL)
        dist.ravel()[a : a + 500_000] = d
        nidx.ravel()[a : a + 500_000] = np.minimum(i, n_r - 1)
    mask = dist <= CORRIDOR + CELL
    H = np.zeros(GX.shape, np.float32)
    la, lo = F.latlon(GX[mask], GZ[mask])
    base_grid = dem.sample(la, lo)
    valid_dtm = 0
    if dtm.files:
        measured = dtm.sample(la, lo)
        valid = np.isfinite(measured)
        base_grid = np.where(valid, measured, base_grid)
        valid_dtm = int(valid.sum())
        for f in dtm.files:
            if 'ds' in f:
                f['ds'].close()
    H[mask] = base_grid - Y0
    # wegbed
    half = rw_pt[nidx] / 2
    ry_n = road_y[nidx]
    blend = _smoothstep(half + 1.5, half + 22, dist)
    H = np.where(mask, ry_n - DIEP + (H - (ry_n - DIEP)) * blend, 0).astype(np.float32)
    # Buiten de strook: de hoogte van het dichtstbijzijnde punt erbinnen. Tot en met 15.3 stond daar 0 (de hoogte van de
    # start), en een huis dat half over de rand stond kwam dan op die hoogte te staan: bij de Posbank 80 m in de lucht.
    buiten = distance_transform_edt(~mask, return_distances=False, return_indices=True)
    H = H[buiten[0], buiten[1]]
    del buiten

    # landgebruik
    def to_px(pts):
        return np.round(np.stack([(pts[:, 0] - xmin) / CELL, (pts[:, 1] - zmin) / CELL], 1)).astype(np.int32)

    land = np.zeros(GX.shape, np.uint8)
    parcel_ids = np.zeros(land.shape, np.int32)
    names = list(osm3d.LAND.keys())
    order = sorted(ways["land"], key=lambda w: osm3d.LAND[w[1]][1])
    for pts, cls, is_line in order:
        if is_line:
            cv2.polylines(parcel_ids, [to_px(pts)], False, 0, thickness=max(1, int(6 / CELL) + 1))
            cv2.polylines(land, [to_px(pts)], False, names.index(cls) + 1, thickness=max(1, int(6 / CELL) + 1))
        elif len(pts) >= 3:
            poly = to_px(pts)
            cv2.fillPoly(land, [poly], names.index(cls) + 1)
            t, oid = landtags.get(id(pts), ({}, 0))
            cx, cz = pts.mean(axis=0)
            dr, ir = tree_r.query([cx, cz])
            hd = math.radians(float(rt.heading[ir]))
            side = 'right' if (cx - rx[ir]) * math.cos(hd) + (cz - rz[ir]) * math.sin(hd) > 0 else 'left'
            pid = parcels.register(t, oid, pts, cls, ir, dr, side)
            cv2.fillPoly(parcel_ids, [poly], pid)
    # gaten in OpenStreetMap (buitenland!) vullen met ESA WorldCover: bos, weide, akker, rots, sneeuw, water
    try:
        from . import landcover

        empty = land == 0
        if empty.any():
            la, lo = F.latlon(GX + CELL / 2, GZ + CELL / 2)
            wc = landcover.sample(la, lo, cache=out_dir / "cache")
            if wc is not None:
                for code, cls in landcover.MAP.items():
                    land[empty & (wc == code)] = names.index(cls) + 1
                log_wc = int((empty & (wc > 0)).sum())
                print(f"WorldCover: {log_wc} lege cellen ingevuld")
    except Exception as e:
        print("WorldCover overgeslagen:", e)
    cols = np.array([osm3d.LAND["meadow"][0]] + [osm3d.LAND[n][0] for n in names], np.float32)
    C = cols[land]
    parcels.paint(C, land, names, parcel_ids, mask, dist, nidx, F, GX, GZ, lib / "gewassen")
    noise = cv2.resize(
        rng.normal(0, 1, (max(2, GX.shape[0] // 6), max(2, GX.shape[1] // 6))).astype(np.float32),
        (GX.shape[1], GX.shape[0]),
        interpolation=cv2.INTER_CUBIC,
    )
    C *= (1 + 0.09 * noise)[..., None]
    verge = (dist > half + 0.5) & (dist < half + 5) & (land != names.index("water") + 1)
    C[verge] = C[verge] * 0.34 + np.array([0.45, 0.56, 0.27]) * 0.66
    grass_edge = mask & (land == names.index('farmland') + 1) & (dist < half + 5.9)
    C[grass_edge] = np.array([0.48, 0.57, 0.27]) * (1 + noise[grass_edge, None] * 0.075)
    water = land == names.index("water") + 1
    # op een brug (OSM bridge=*) loopt het water onder de weg door; elders blijft er een strook land langs de weg
    om = omgeving.Omgeving(elements, F.xz)
    bruggen = [
        (a, b) for a, b, s in structures(rt, elements, np.arange(n_r) * STEP, rt.lat[:n_r], rt.lon[:n_r]) if s == "brug"
    ]
    brug = np.zeros(n_r, bool)
    for a, b in bruggen:
        brug[int(a / STEP) : int(b / STEP) + 1] = True
    shore = water & (dist < half + 6) & ~brug[nidx]
    if shore.any():
        land[shore] = names.index("meadow") + 1
        C[shore] = np.array(osm3d.LAND["meadow"][0]) * (1 + 0.09 * noise[shore])[:, None]
        water = land == names.index("water") + 1
    from . import dakvorm

    vormen, echt = {}, {}
    if gebouwen:
        ways["buildings"], vormen, echt = pandvorm.verrijk(ways["buildings"], gebouwen, F, dakvorm)
    # Water uit de kaart krijgt één peil en een oever of een kade (omgeving.py). Dat gebeurt eerst, op de gemeten hoogte.
    nat = om.water(
        H,
        C,
        xs,
        zs,
        np.stack([rx, rz], 1),
        rw_pt / 2,
        brug,
        [p for p, t in ways["roads"] if not t.get("tunnel")],
        [p for p, _, _ in ways["buildings"] if len(p) >= 4],
        [osm3d.road_style(t)[0] for _, t in ways["roads"] if not t.get("tunnel")],
    )
    for a, b in om.routebruggen:  # kruisingen met water die in de kaart geen brug heten
        i, j = int(a / STEP), min(n_r - 1, int(math.ceil(b / STEP)))
        recht = np.linspace(road_y[i], road_y[j], j - i + 1)
        road_y[i : j + 1] = np.maximum(road_y[i : j + 1], recht)  # het dek zakt niet mee met de oever
        if not any(x <= b and y >= a for x, y in bruggen):
            bruggen.append((a, b))
    # Wat overblijft (WorldCover, bergrivieren): per watervlak één waterpeil (laag in het dal), oevers lopen ernaar af.
    # Smalle of hellende 'water'-vlekken (sloot op een talud, WorldCover-ruis) worden weide: geen blauwe ondergrond.
    rest = water & ~nat & ~om.oever if om.peilen else water
    wl = (rest & (dist > half + 4)).astype(np.uint8)
    if wl.any():
        nlab, lab = cv2.connectedComponents(wl, connectivity=8)
        for k in range(1, nlab):
            cell = lab == k
            hk = H[cell]
            nk, rise = int(cell.sum()), float(np.ptp(hk))
            if nk < 4 or (nk < 60 and rise > 1.2):  # vlekje op een helling: weide
                land[cell] = names.index("meadow") + 1
                C[cell] = np.array(osm3d.LAND["meadow"][0]) * (1 + 0.09 * noise[cell])[:, None]
            elif rise <= 2.5:  # plas, vijver, meer: vlak waterpeil
                H[cell] = float(np.percentile(hk, 20)) - 0.6
            else:  # rivier of beek: volgt het dal
                H[cell] -= 0.6
        water = land == names.index("water") + 1
    # rasterpunten die (door de 5 m-cellen) net buiten het echte watervlak vallen: oever, geen blauwe verf
    rand = water & ~nat & om.oever if om.peilen else np.zeros_like(water)
    land[rand] = names.index("meadow") + 1
    C[rand] = np.array(osm3d.LAND["meadow"][0]) * (1 + 0.09 * noise[rand])[:, None]
    C = np.clip(C, 0, 1)
    terras = terrassen(
        H, xmin, zmin, CELL, [p for p, _, _ in ways["buildings"]], np.where(mask, dist, np.inf), half, water
    )
    bodem = Grond(xmin, zmin, CELL, H, Weglijn(rx, rz, road_y, rw_pt, tree_r, brug))
    if om.peilen:
        bodem.zet_water(om.natuurlijk(), cv2.dilate((nat | om.oever).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
    side_roads = SideRoads(ways["roads"], bodem, CORRIDOR)
    side_roads.bruggen, side_roads.ploeg = om.bruggen, ploeg
    CHECK_LEVEL = side_roads.level_terrain(H, xs, zs, CELL, np.where(mask, dist, np.inf), half, water)

    def h_at(x, z):
        """Hoogte van de grond op losse punten (app3d/grond.py)."""
        shp = np.shape(x)
        y = bodem.y(np.stack([np.ravel(x), np.ravel(z)], 1)).astype(np.float32)
        return y.reshape(shp) if shp else y[0]

    # wegen en gebouwen als masker (geen bomen op de weg of in een huis)
    block = np.zeros(GX.shape, np.uint8)
    for pts, t in ways["roads"]:
        w, _ = osm3d.road_style(t)
        cv2.polylines(block, [to_px(pts)], False, 1, thickness=max(1, int(round((w + 3) / CELL))))
    for pts, _, _ in ways["buildings"]:
        if len(pts) >= 3:
            cv2.fillPoly(block, [to_px(pts)], 1)

    tiles: dict[tuple[int, int], dict] = {}

    def T(x, z):
        key = (int(math.floor(x / TILE)), int(math.floor(z / TILE)))
        if key not in tiles:
            tiles[key] = {
                "walls": [],
                "roofs": [],
                "water": [],
                **{k: [] for k in SURFACES},
                "randen": [],
                "inst": {},
                "b": {},
            }
        return tiles[key]

    water_id = names.index("water") + 1
    CHECK = {"buildings_moved": 0, "buildings_removed": 0, "objects_moved": 0, "objects_removed": 0}

    def clear_building(P):
        """Gebouw vrij van de weg houden (GPS van de route en OSM liggen soms een paar meter uit elkaar).
        -> verschoven voetafdruk, of None als het gebouw echt op de weg staat."""
        for attempt in range(3):
            nxt = np.roll(P, -1, 0)
            S = np.concatenate(
                [
                    P[k] + (nxt[k] - P[k]) * np.linspace(0, 1, max(2, int(np.linalg.norm(nxt[k] - P[k])) + 1))[:, None]
                    for k in range(len(P))
                ]
            )
            d, i = tree_r.query(S)
            deficit = rw_pt[i] / 2 + 0.6 - d
            # weg dwars door het gebouw: routepunten binnen de voetafdruk
            ext = float(np.linalg.norm(P - P.mean(0), axis=1).max())
            near = tree_r.query_ball_point(P.mean(0), ext)
            poly = P.astype(np.float32).reshape(-1, 1, 2)
            inside = any(cv2.pointPolygonTest(poly, (float(rx[j]), float(rz[j])), False) >= 0 for j in near)
            if deficit.max() <= 0 and not inside:
                return P
            if inside or deficit.max() > 5 or attempt == 2:
                return None
            bad = deficit > 0
            v = (S[bad] - np.stack([rx[i[bad]], rz[i[bad]]], 1)).mean(0)
            n = float(np.linalg.norm(v))
            if n < 1e-3:
                return None
            P = P + v / n * (float(deficit.max()) + 0.3)
        return None

    def inst(kind, x, z, *rest):
        # nooit op de weg: te dicht bij de route -> opzij schuiven tot naast de berm. Na het schuiven opnieuw
        # controleren (in haarspeldbochten ligt er aan de andere kant weer weg); lukt het niet, dan weglaten.
        if kind in ("hedge", "fence", "wall"):
            # lange stukken: midden én beide uiteinden moeten naast de weg liggen (in bochten steekt het anders over het asfalt)
            Lh = float(rest[0]) / 2 if rest else 1.0
            ang_ = float(rest[1]) if len(rest) > 1 else 0.0
            ex, ez = math.cos(ang_) * Lh, -math.sin(ang_) * Lh
            for qx, qz in ((x, z), (x + ex, z + ez), (x - ex, z - ez)):
                dq, iq = tree_r.query([qx, qz])
                if dq < rw_pt[iq] / 2 + 0.25:
                    CHECK["objects_removed"] += 1
                    return
        else:
            small = (
                kind
                in (
                    "lamp",
                    "pole",
                    "signpole",
                    "trafficlight",
                    "bench",
                    "bin",
                    "hydrant",
                    "rack",
                    "mailbox",
                    "delineator",
                )
                or kind.startswith("sign")
                or (kind.startswith("bd_") and not _straal(kind, rest))
                or kind[3:] in functies.KLEIN | omgeving.KLEIN
            )
            for attempt in range(4):
                dq, iq = tree_r.query([x, z])
                need = rw_pt[iq] / 2 + (0.8 if small else max(2.5, 0.5 + _straal(kind, rest)))
                if dq >= need - 1e-3:
                    break
                if attempt == 3:
                    CHECK["objects_removed"] += 1
                    return
                vx, vz = x - rx[iq], z - rz[iq]
                if dq < 1e-3:
                    hd = math.radians(float(rt.heading[iq]))
                    vx, vz = math.cos(hd), math.sin(hd)
                    dq = 1.0
                x, z = rx[iq] + vx / dq * (need + 0.05), rz[iq] + vz / dq * (need + 0.05)
                CHECK["objects_moved"] += 1
        ci, cj = int((z - zmin) / CELL), int((x - xmin) / CELL)
        if 0 <= ci < land.shape[0] and 0 <= cj < land.shape[1] and land[ci, cj] == water_id:
            CHECK["objects_removed"] += 1  # geen bomen of palen in het meer
            return
        y = float(h_at([x], [z])[0])
        T(x, z)["inst"].setdefault(kind, []).append(
            [round(float(x), 2), round(y, 2), round(float(z), 2), *[round(float(r), 3) for r in rest]]
        )
        return True

    from app import config as _cfg

    _w3 = _cfg.shared().get("world3d") or {}
    # --- zijwegen: linten met rand, stoep en belijning, aangesloten op de route (app3d/zijwegen.py)
    prog("wegen", 0.45)
    if ortho is not None and hasattr(ortho, "vooruit"):  # ophalen terwijl wij rekenen; hieronder liggen ze dan al klaar
        gi, gj = np.nonzero(mask)
        vak = np.unique(np.stack([np.floor(xs[gj] / TILE), np.floor(zs[gi] / TILE)], 1), axis=0) * TILE
        ortho.vooruit([(F.latlon(x, z), F.latlon(x + TILE, z + TILE)) for x, z in vak.tolist()], TILE / 1024)
    om.teken_water(T, TILE)
    side_roads.haaientanden = functies.taal(F.lat0, F.lon0) == 'nl'
    huizen = np.array([p.mean(axis=0) for p, _, _ in ways["buildings"] if len(p) >= 3]).reshape(-1, 2)
    road_urban = _bebouwde_kom(rx, rz, seg_n, huizen)
    per_pt = lambda a: np.repeat(np.asarray(a), 10, axis=0)[np.minimum(np.arange(n_r), seg_n * 10 - 1)]
    straat = np.array([h in STREETS for h in road_hw])
    kom_pt = gaussian_filter1d(per_pt(road_urban).astype(float), 5.0, mode="nearest") > 0.5
    side_roads.draw(
        T,
        huizen,
        dict(
            kleur=per_pt(road_c),
            stoep=kom_pt & per_pt(straat),
            berm=~kom_pt & (rw_pt >= 3.6),
            dubbel=omit,
            kade=[v for v, _ in om.kade()],
            raster=(xmin, zmin, CELL),
            tegel=TILE,
        ),
    )
    for tl in tiles.values():  # stoepranden: rechtopstaand beton
        for pos, col in tl.pop("randen", ()):
            uv = np.stack([pos[:, 0] + pos[:, 2], pos[:, 1]], 1)
            for lijst, v in zip(tl["b"].setdefault("concrete", ([], [], [])), (pos, uv, col)):
                lijst.append(v)
    road_junc = side_roads.road_junctions(rt.dist)
    armen = side_roads.verkeer(rt.dist, per_pt(road_hw))
    # --- terrein: één net per tegel, met de verharding eruit gesneden (app3d/grond.py)
    prog("terreintegels", 0.48)
    terrain_parts: dict[tuple[int, int], tuple] = {}
    ci, cj = np.nonzero(mask[:-1, :-1] & mask[1:, :-1] & mask[:-1, 1:] & mask[1:, 1:])
    rand_ = dist - half
    fijn = np.min([rand_[ci + a, cj + b] for a in (0, 1) for b in (0, 1)], axis=0) < BEREIK + 2.0
    if om.peilen:  # ook langs het water, anders wordt de oever een zaagtand
        bij = cv2.dilate((nat | om.oever).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        fijn |= bij[ci, cj]
    tkeys = np.stack([np.floor((xs[cj] + CELL / 2) / TILE), np.floor((zs[ci] + CELL / 2) / TILE)], 1).astype(int)
    tegelrij, bij = np.unique(tkeys, axis=0, return_inverse=True)
    volg = np.argsort(bij.ravel(), kind="stable")
    tegelrij = [tuple(k) for k in tegelrij.tolist()]
    groepen = np.split(volg, np.cumsum(np.bincount(bij.ravel()))[:-1])
    werk = ((np.stack([ci[g], cj[g]], 1), fijn[g], *side_roads.dek(k)) for k, g in zip(tegelrij, groepen))
    for k_, (P_, N_, idx_) in zip(tegelrij, ploeg.verdeel(grond_tegel, bodem, werk)):
        terrain_parts[k_] = P_, N_, grond_kleuren(bodem, C, P_), idx_
        T((k_[0] + 0.5) * TILE, (k_[1] + 0.5) * TILE)
    midden = (np.array(tegelrij, float).reshape(-1, 2) + 0.5) * TILE
    klok.aandeel("tegels", int((tree_r.query(midden)[1] * STEP < klok.START).sum()), len(tegelrij))
    CHECK["junctions"] = len(road_junc)
    CHECK["bruggen"] = len(bruggen) + len(om.bruggen.lijst)
    CHECK["terrain_levelled"] = CHECK_LEVEL
    CHECK["terrassen"] = terras

    # --- luchtfoto's voor het terrein
    ortho_ok: dict = {}
    ortho_img: dict = {}  # alleen tegels met gebouwen, voor de dakkleur: een foto is 3 MB en een gebied heeft er honderden
    if ortho is not None:
        from .ortho import tile_texture

        met_huis = set()
        for w in ways["buildings"]:
            a, b = np.floor(np.asarray(w[0], float).min(0) / TILE), np.floor(np.asarray(w[0], float).max(0) / TILE)
            met_huis |= {(x, z) for x in range(int(a[0]), int(b[0]) + 1) for z in range(int(a[1]), int(b[1]) + 1)}

        keys = list(terrain_parts)
        for k_i, key in enumerate(keys):
            if k_i % 5 == 0:
                prog(f"luchtfoto's ({k_i}/{len(keys)})", 0.45 + 0.08 * k_i / max(len(keys), 1))
            try:
                with klok.deel("luchtfoto's ophalen en rechtzetten"):
                    tex = tile_texture(ortho, F, key[0] * TILE, key[1] * TILE, TILE, 1024)
            except Exception as e:
                print("Luchtfoto mislukt:", e)
                tex = None
            if tex is not None:
                cv2.imwrite(
                    str(out_dir / "tiles" / f"{key[0]}_{key[1]}_ortho.jpg"), tex, [cv2.IMWRITE_JPEG_QUALITY, 82]
                )
                ortho_ok[key] = getattr(ortho, "last_src", "") or ""
                if key in met_huis:
                    ortho_img[key] = tex

    # --- gebouwen
    prog("gebouwen", 0.55)
    import mapbox_earcut as earcut

    nb = 0
    wall_samples = []
    from . import buildings

    reg = buildings.region(F.lat0, F.lon0, float(np.median(rt.ele)))
    bcent = []
    footprints = []
    verre_huizen = []  # zie verteland.py
    # langs de route op volgorde: de foto's voor de gevels blijven dan in het geheugen (veel sneller)
    blds = sorted(ways["buildings"], key=lambda w: int(tree_r.query(np.asarray(w[0], float).mean(0))[1]))
    # Hoe stedelijk is de omgeving? Aantal gebouwen binnen 100 m: buitengebied, dorp, kleine stad, stad.
    # Zonder hoogte in OSM bepaalt dat hoeveel verdiepingen een huis mag krijgen (anders worden boerderijen en
    # dorpshuizen flats van drie lagen met een enorm dak).
    _bc = np.array([np.asarray(w[0], float).mean(0) for w in blds]) if blds else np.zeros((0, 2))
    _btree = cKDTree(_bc) if len(_bc) else None

    def max_floors(cen, area, btype):
        n100 = len(_btree.query_ball_point(cen, 100.0)) if _btree is not None else 0
        if btype in ("apartments", "office", "hotel", "hospital", "school", "commercial", "retail"):
            return 2 if n100 < 12 else 3 if n100 < 45 else 5
        lim = 2 if n100 < 45 else 3 if n100 < 90 else 4  # buitengebied en dorp: hooguit 2 lagen
        if area < 90 or (n100 < 12 and area < 160):
            lim = min(lim, 1 if area < 55 else 2)
        return lim

    # staat er op deze punten een ander gebouw? (overstek en ramen niet in het huis van de buren)
    from shapely import STRtree, points as _punten

    _bv = [pandvorm.grondvlak(w[0], w[1]) if len(w[0]) >= 4 else None for w in blds]
    _bboom = STRtree(_bv)

    def bij_buren(q, zelf):
        uit = np.zeros(len(q), bool)
        k, i = _bboom.query(_punten(np.asarray(q, float)), predicate='intersects')
        uit[k[i != zelf]] = True
        return uit

    buurt = bouwstijl.Buurt(_bc, [w[1] for w in blds])
    rij_van = rijen.vind(_bv, [w[2] for w in blds])
    typen, bijzonder_bij = {}, []

    def vast_aan(P, zelf):
        """Staat dit huis tegen een ander aan? (rijtje, twee onder één kap)"""
        d, i = _btree.query(P.mean(0), k=min(7, len(_bc)))
        ring = np.concatenate([P, (P + np.roll(P, -1, 0)) / 2])
        klein = (
            32 if rij_van[zelf] else max(32, 0.45 * cv2.contourArea(np.asarray(P, np.float32)))
        )  # geen aangebouwde garage
        for k in np.atleast_1d(i):
            if k == zelf or k >= len(blds) or len(blds[k][0]) < 4:
                continue
            q = np.asarray(blds[k][0], np.float32).reshape(-1, 1, 2)
            if (
                cv2.contourArea(q) > klein
                and sum(cv2.pointPolygonTest(q, (float(a), float(b)), True) > -0.45 for a, b in ring) >= 2
            ):
                return True
        return False

    CHECK["floors_capped"] = 0
    # wat voor gebouw is het? (functies.py)
    werk = functies.Functies(elements, F.xz)
    functie_van = werk.koppel(blds)
    streektaal = functies.taal(F.lat0, F.lon0)
    soorten = {}

    def vrij(x, z, ruimte):
        """Kan hier iets staan zonder op de route, een zijweg of het fietspad te komen?"""
        dq, iq = tree_r.query([x, z])
        return (
            dq > rw_pt[iq] / 2 + ruimte + 0.35 and not side_roads.on_road(np.array([x]), np.array([z]), ruimte + 0.2)[0]
        )

    def open_grond(X, Z):
        """Punten zonder route, zijweg of water: hier mag een gazon liggen."""
        dq, iq = tree_r.query(np.stack([X, Z], 1))
        ri = np.clip(((Z - zmin) / CELL + 0.5).astype(int), 0, land.shape[0] - 1)
        ci = np.clip(((X - xmin) / CELL + 0.5).astype(int), 0, land.shape[1] - 1)
        return (dq > rw_pt[iq] / 2 + 1.0) & (land[ri, ci] != water_id) & ~side_roads.on_road(X, Z, 0.5)

    def kas_neer(model, x, y, z, hoek):
        T(x, z)["inst"].setdefault("eu_" + model, []).append(
            [round(float(x), 2), round(y, 2), round(float(z), 2), 1.0, round(hoek, 3)]
        )

    klok.aandeel(
        "panden",
        sum(1 for q in blds if tree_r.query(np.asarray(q[0], float).mean(0))[1] * STEP < klok.START),
        len(blds),
    )
    CHECK["verre_ramen"] = 0
    # Kastelen en kloosters in Duitsland zijn bijna altijd gepleisterd; hun kerk hoort erbij.
    burchten = [
        np.asarray(p, float).mean(0)
        for p, t, _ in blds
        if t.get('gf_source') == 'basemap.de' and (bouwboek.burcht(t) or t.get('building') == 'monastery')
    ]
    burchten = cKDTree(np.array(burchten)) if burchten else None
    for bi, (pts, t, oid) in enumerate(blds):
        if len(pts) < 4:
            continue
        P = pts[:-1] if np.allclose(pts[0], pts[-1]) else pts
        if len(P) < 3:
            continue
        cen = P.mean(0)
        dr, ir = tree_r.query(cen)
        if dr > CORRIDOR:
            continue
        area = 0.5 * abs(np.dot(P[:, 0], np.roll(P[:, 1], 1)) - np.dot(P[:, 1], np.roll(P[:, 0], 1)))
        vorm = vormen.get(t.get('gf_vorm'))
        hoven = [np.asarray(q, float) for q in t.get('gf_hoven', ())]
        if vorm:
            hoven = [np.asarray(r.coords)[:-1] for r in vorm.delen[0].interiors]
        if hoven:
            area = float(pandvorm.Polygon(P, hoven).area)
        if area < 6:
            continue
        t, voet = pandvorm.maatvoering(pandvorm.lokaal(heights, P, t), vorm is not None)
        verschuiving = np.zeros(2)
        P2 = clear_building(np.asarray(P, float))
        if P2 is None:
            CHECK["buildings_removed"] += 1
            continue
        if not np.allclose(P2, P, rtol=0, atol=1e-6):
            CHECK["buildings_moved"] += 1
            verschuiving = (P2 - P).mean(0)
            hoven = [q + verschuiving for q in hoven]
            if vorm:
                vorm.schuif(*verschuiving)
            P = P2
            cen = P.mean(0)
            dr, ir = tree_r.query(cen)
        slot = bouwboek.burcht(t) or t.get('building') == 'monastery'
        if (
            burchten is not None
            and (slot or t.get('building') in ('church', 'chapel'))
            and burchten.query(cen)[0] < 60
            and not europa.tag(t, 'building:colour', 'building:color', 'building:material')
        ):
            t = {**t, 'building:colour': '#f2ede0', 'building:material': 'plaster'}
        # functies van dit gebouw; een heel gebouw (school, brandweer) krijgt ook de bijpassende vorm
        fs = functie_van.get(bi, []) if dr < 160 and not voet else []
        heel = next((f[0] for f in fs if f[0] in functies.HEEL), None)
        if heel and area > 45 and t.get('building') in (None, 'yes', 'public', 'civic', 'commercial', 'retail'):
            t = {
                **t,
                'building': 'retail'
                if heel in ('supermarkt', 'bouwmarkt', 'garage')
                else 'yes'
                if heel in ('hotel', 'dorpshuis', 'museum', 'station')
                else 'school',
            }
        wall_h, shape = osm3d.building_params(t, area)
        # Hoogte van de vloer: de grond bij de gevel aan de straat, nooit meer dan 1,2 m onder het hoogste punt van de grond
        # en, als dat kan, ook niet hoog op poten. Onder de vloer komt een sokkel tot in de grond.
        rand = np.concatenate([np.linspace(a, b, 5) for a, b in zip(P, np.roll(P, -1, 0))])
        hg = np.asarray(h_at(rand[:, 0], rand[:, 1]), float)
        voorkant = float(np.median(hg[np.argsort(tree_r.query(rand)[0])[:3]]))
        laagste = float(hg.min())
        base = max(min(voorkant if dr < 60 else laagste, laagste + 1.3), float(hg.max()) - 1.2, laagste) - 0.2
        maaiveld = base + 0.2
        base += voet
        top = base + 0.2 + wall_h
        brng = np.random.default_rng(abs(int(oid)) % (2**32))
        fac = np.array(FACADES[brng.integers(len(FACADES))], float)
        hd = math.radians(float(rt.heading[ir]))
        side = 'right' if (cen[0] - rx[ir]) * math.cos(hd) + (cen[1] - rz[ir]) * math.sin(hd) > 0 else 'left'
        reg = europa.STYLES[kit.zone(ir)][1]
        med = None
        # dakkleur uit de luchtfoto (rood, grijs, zink, grind...)
        okey = (int(math.floor(cen[0] / TILE)), int(math.floor(cen[1] / TILE)))
        if (
            okey in ortho_img
            and ortho_ok.get(okey, "s2cloudless") != "s2cloudless"
            and europa.rgb(europa.tag(t, "roof:colour", "roof:color")) is None
        ):
            oi = ortho_img[okey]
            sc_ = oi.shape[1] / TILE
            poly = np.round((P - np.array([okey[0] * TILE, okey[1] * TILE])) * sc_).astype(np.int32)
            with klok.deel("dakkleur uit de luchtfoto"):
                med = roof_from_ortho(oi, poly)
        rect = cv2.minAreaRect(P.astype(np.float32))
        (rcx, rcy), (rw_, rh_), ang = rect
        rect_area = max(rw_ * rh_, 1e-6)
        gable = shape != "flat" and area / rect_area > 0.65 and area < 1500  # ook L-vormige huizen een pannendak
        tile = T(*cen)
        bcent.append(cen)
        footprints.append(P)
        verre_huizen.append((cen[0], base - 0.4, cen[1], *rect[1], wall_h, -math.radians(rect[2])))
        if t.get('building') == 'greenhouse' and area > 30 and omgeving.kassen(P, kas_neer, h_at):
            CHECK["greenhouses"] = CHECK.get("greenhouses", 0) + 1
            continue
        kant = bijzonder.model(t)
        if kant and inst('eu_' + kant, float(cen[0]), float(cen[1]), 1.0, math.atan2(rx[ir] - cen[0], rz[ir] - cen[1])):
            CHECK["bijzonder"] = CHECK.get("bijzonder", 0) + 1
            continue
        eigen = bijzonder.soort(t, P, area, buurt.dichtheid(cen))
        if eigen:
            out = buildings.Out()
            hoogte = laagste
            if eigen == 'woonboot':  # drijft op het water, niet op de bodem
                hoogte = laagste if om.peil(cen) is None else om.peil(cen) + 0.1
            bijzonder.maak(eigen, out, t, P, hoogte, area, rect, brng)
            _bij(tile, out)
            typen[eigen] = typen.get(eigen, 0) + 1
            bijzonder_bij.append((eigen, cen))
            CHECK["bijzonder"] = CHECK.get("bijzonder", 0) + 1
            nb += 1
            continue
        kies_t = time.perf_counter()
        st = kit.choose(kit.zone(ir), t, oid, cen, area, min(rw_, rh_), int(ir) * STEP, side, dr, med)
        # bouwjaar en plek bepalen de stijl (bouwstijl.py)
        n100 = buurt.dichtheid(cen)
        rij = rij_van[bi]
        woont = area > 32 and t.get('building') in bouwstijl.WOONHUIS and not st.get('shop') and not heel
        if rij and 'jaar' in rij and not bouwstijl.jaartal(t):
            jaar, bekend = rij['jaar'], False
        else:
            jaar, bekend = buurt.jaar(
                rij['cen'] if rij else cen, t, n100, kit.zone(ir) if woont else None, None if rij else oid
            )
            if rij and woont and not bekend:
                rij['jaar'] = jaar
        hoogte = bouwboek.maat(t.get('height')) or wall_h + (0 if shape == 'flat' else 2.5)
        st['dak_foto'] = med
        vast = vast_aan(P, bi)
        wat = 'woning' if st.get('shop') else bouwstijl.soort(t, area, hoogte, n100, jaar, vast)
        doel = heel
        if not doel and fs and t.get('building') in ('retail', 'yes', 'commercial'):
            doel = 'horeca' if fs[0][0] in ('restaurant', 'cafe', 'ijssalon', 'snackbar') else 'winkel'
        eigen_ = karakter.bij(*F.latlon(*cen))
        t = karakter.vakwerk(eigen_, t, jaar, wat, oid)
        plan = bouwboek.kies(
            t, kit.zone(ir), cen, oid, wat, doel, jaar, bekend, n100, vast, area, min(rw_, rh_), vorm, rij
        )
        gevel = gevels.gevel if plan else buildings.facade
        streek = st if not plan else dict(st)
        bouwstijl.kies(streek, t, kit.zone(ir), cen, area, hoogte, n100, jaar, vast, streektaal)
        kit.audit[-1].update(jaar=jaar, bekend=bekend, wat=wat, stijl=st.get('bouw', ''))
        typen[wat] = typen.get(wat, 0) + 1
        klok.tel("keuzes per pand", time.perf_counter() - kies_t)
        if plan:
            # Neem handmatig opgegeven kleuren en materialen rechtstreeks uit de bron over.
            straatbeeld = kit.observe(int(ir) * STEP, side) if kit.audit[-1]['photo'] else None
            straatje = (kit.zone(ir), *np.floor(np.asarray(rij['cen'] if rij else cen) / 110).astype(int))
            st = bouwboek.stijl(
                st, plan, t, med, straatbeeld, streek if kit.zone(ir) in bouwstijl.BEKEND else None, straatje
            )
            st = karakter.stijl(eigen_, st, t, plan, straatje, oid, med)
            st['afwerking'] = bouwdelen.kies(plan, kit.zone(ir), oid, t)
            st['kapmaat'] = bool(t.get('roof:height'))
            if st['afwerking']:
                kit.audit[-1]['onderdelen'] = st['afwerking']
            # Vervang de voorlopige cataloguskeuze ook in de telling van de wereld.
            voorlopig = kit.audit[-1]['edition']
            hits = kit.catalog.hits
            if voorlopig in hits:
                hits[voorlopig] -= 1
                if not hits[voorlopig]:
                    del hits[voorlopig]
            hits[plan.ontwerp.naam] = hits.get(plan.ontwerp.naam, 0) + 1
            roofc = st['roofcol']
            top = base + 0.2 + plan.goot
            gable = plan.dak != 'plat'
            kit.audit[-1].update(
                model=plan.code,
                referentie=plan.referentie,
                familie=plan.ontwerp.familie or plan.ontwerp.naam,
                modelstreek=plan.ontwerp.streek,
                jaar=plan.jaar,
                detail=st['accent'],
                wall=st['wall'],
                roof=st['roof'],
                stijl=plan.ontwerp.naam,
                gebruik=plan.ontwerp.gebruik,
                lagen=plan.lagen,
                kap='gemeten' if vorm else plan.dak,
                edition='bouwboek',
            )
            if plan.ontwerp.gebruik in bouwboek.GEBED:
                CHECK['churches'] = CHECK.get('churches', 0) + 1
        else:
            roofc = st['roofcol']
            if heel in functies.STIJL:
                st.update(functies.STIJL[heel], accent='', shop=False, plain=False)
            if (
                not (t.get('height') or t.get('building:levels'))
                and not st['plain']
                and t.get('building')
                in ('house', 'detached', 'residential', 'yes', 'terrace', 'farm', 'semidetached_house', 'apartments')
            ):
                fl = europa.SHAPES[st['type']][2]
                lim = max_floors(cen, area, t.get('building'))
                if fl > lim:
                    fl = lim
                    CHECK["floors_capped"] += 1
                wall_h = fl * brng.uniform(2.74, 3.10)
                top = base + 0.2 + wall_h
            if t.get('roof:shape'):
                gable = t['roof:shape'] != 'flat' and area / rect_area > 0.65 and area < 1500
            elif st['type'] in (9, 11):
                gable = False
            if gable and not vorm and (t.get("roof:height") or t.get("height")):
                try:
                    rise = float(str(t.get('roof:height', wall_h * 0.25)).split()[0])
                    if t.get('gf_streekdak') and not t.get('roof:height'):  # alleen de totale hoogte is gemeten
                        # niet 'half' noemen: dat is hierbuiten de halve wegbreedte van elke plek (fout tot 15.10.1)
                        halve_diepte = min(rw_, rh_) / 2
                        rise = min(math.tan(math.radians(st['pitch'])) * halve_diepte, 0.42 * float(t['height']), 7.0)
                    if t.get('height'):
                        top = base + 0.2 + max(2.45, float(str(t['height']).split()[0]) - rise)
                    st['pitch'] = math.degrees(math.atan2(max(0.3, rise), max(0.4, min(rw_, rh_) * 0.5)))
                except (TypeError, ValueError):
                    pass
            if not st.get('bouw'):
                dakvorm.tijdvak(st, jaar, np.random.default_rng(europa.key('jaar', oid)))
            if not gable and not vorm:
                kit.audit[-1]["roof"] = st["roof"] if t.get("roof:material") else "eu_zink"
        detailed = dr < 90  # alleen wat je vanaf de weg goed ziet krijgt ramen in 3D
        out = buildings.Out()
        if not plan and (
            t.get("building") in ("church", "cathedral", "chapel", "basilica")
            or t.get("amenity") == "place_of_worship"
            and t.get('religion') == 'christian'
        ):
            kit.audit[-1].update(model="kerk", detail="toren" if area > 110 else "kapel")
            col_c = (
                np.clip(np.array([0.86, 0.80, 0.68]) * 0.6 + fac * 0.4, 0.3, 0.95)
                if reg in ("med", "alps")
                else np.clip(fac, 0.3, 0.9)
            )
            buildings.church(
                out,
                P,
                base,
                rect,
                brng,
                reg,
                col_c,
                np.clip(np.power(np.clip(roofc * 1.1, 0.1, 0.9), 2.2) * 1.28, 0.03, 0.9),
                campanile=area > 110 and t.get("building") != "chapel",
            )
            for m_, (pp, uu, cc) in out.d.items():
                if pp:
                    tile["b"].setdefault(m_, ([], [], []))
                    tile["b"][m_][0].append(np.array(pp))
                    tile["b"][m_][1].append(np.array(uu))
                    tile["b"][m_][2].append(np.array(cc))
            CHECK["churches"] = CHECK.get("churches", 0) + 1
            nb += 1
            continue
        ring = np.vstack([P, P[:1]])
        draai = np.dot(P[:, 0], np.roll(P[:, 1], -1)) - np.dot(P[:, 1], np.roll(P[:, 0], -1))
        # straatgevel (deur): de langste gevel die naar de route kijkt
        edges = []
        for a, b in zip(ring[:-1], ring[1:]):
            L = float(np.linalg.norm(b - a))
            if L < 0.05:
                continue
            t2 = (b - a) / L
            nrm2 = np.array([-t2[1], t2[0]])
            mid = (a + b) / 2
            if draai > 0:  # zorg dat a->b zo loopt dat de normaal naar buiten wijst
                a, b = b, a
                t2 = -t2
                nrm2 = -nrm2
            dw, iw = tree_r.query(mid)
            facing = float(np.dot(nrm2, np.array([rx[iw], rz[iw]]) - mid)) > 0.3 * dw and dw < 70
            edges.append((a, b, L, nrm2, facing, dw))
        door_i = max(range(len(edges)), key=lambda k: (edges[k][4], edges[k][2] / max(edges[k][5], 4))) if edges else -1
        met_tuin = False
        gebruik = plan.ontwerp.gebruik if plan else 'vrij' if st['type'] < 8 else 'flat'
        tuin = gebruik in ('vrij', 'rij', 'boerderij')
        groen = tuin or gebruik in ('flat', 'school')  # hier een gazon voor de deur, geen eigen tuintjes
        if not voet and door_i >= 0 and dr < 75 and groen and not st['plain'] and not fs:
            a, b, L, normal, facing, dw = edges[door_i]
            if facing:

                def pad(A, B, kleur):
                    side_roads.kleed("pavement", np.concatenate([A, B[::-1]]), kleur)

                rand = rw_pt[tree_r.query((a + b) / 2)[1]] / 2 + 1.9  # halve weg plus stoep
                met_tuin = bool(
                    tuinen.voortuin(
                        out,
                        a,
                        b,
                        normal,
                        dw - rand,
                        st,
                        np.random.default_rng(europa.key('tuin', oid)),
                        h_at=h_at,
                        vrij=vrij,
                        inst=inst,
                        strook=pad,
                        leg=lambda Q: side_roads.kleed("gazon", Q, tuinen.GAZON, 0.035),
                        open_=open_grond,
                        buur=lambda q: bij_buren(q, bi),
                        huis=tuin,
                    )
                )
                CHECK["tuinen"] = CHECK.get("tuinen", 0) + met_tuin
        if not voet and door_i >= 0 and dr < 42 and (not plan or tuin) and not st['plain'] and not met_tuin:
            a, b, L, normal, facing, dw = edges[door_i]
            gr = np.random.default_rng(europa.key('garden', oid))
            if facing and L >= 7 and dw > 8 and not fs and gr.random() < 0.66:
                q = (a + b) * 0.5 + normal * 2.7 + (b - a) * gr.choice([-0.255, 0.255])
                ends = q + np.array([-1.45, 0.0, 1.45])[:, None] * (b - a) / L
                distances, ii = tree_r.query(ends)
                if (distances > rw_pt[ii] * 0.5 + 3).all() and np.ptp(h_at(*ends.T)) < 0.32:
                    asset = kit.catalog.pick('garden', gr, t, kit.observe(ir * STEP, side))
                    if asset:
                        inst('eu_' + asset, *q, 1.0, math.atan2(normal[0], normal[1]))
        stukken = {}
        if vorm:  # per gevel de echte daklijn; 'top' is de gewone goothoogte
            stukken = {k: vorm.gevels(e[0], e[1], e[3]) for k, e in enumerate(edges)}
            goten = [(s[2], s[1] - s[0]) for v in stukken.values() for s in v if s[1] - s[0] > 1]
            if goten:
                goten.sort()
                som = np.cumsum([g[1] for g in goten])
                top = base + 0.2 + max(1.8, goten[int(np.searchsorted(som, som[-1] / 2))][0])
                if plan and not t.get('building:levels'):
                    kit.audit[-1]['lagen'] = max(1, round((top - base - 0.2) / 3))
        if plan:
            kit.audit[-1]['kaart'] = pandvorm.meting(t, P, hoven, vorm, verschuiving, plan, voet, top - maaiveld, area)
        # --- puien: welke gevel, welk stuk (zie functies.gevel). Grote gebouwen zie je ook van verder dan 70 m.
        puien = {}
        if fs and edges and top - base > 2.3:
            voor = door_i
            if not edges[voor][4]:
                voor = max(
                    range(len(edges)),
                    key=lambda k: (
                        edges[k][2]
                        * max(0.0, float(np.dot(edges[k][3], [rx[ir] - cen[0], rz[ir] - cen[1]])) / max(dr, 1))
                    ),
                )
            fh = min(3.7, (top - base - 0.3) / max(1, round((top - base - 0.3) / 3.0)))
            for k, soort_, naam, s0, s1 in functies.gevel(edges, fs, voor):
                a, b, L, normal, _, dw = edges[k]
                along = (b - a) / L
                mid = a + along * (s0 + s1) / 2
                hoek = math.atan2(normal[0], normal[1])
                grond = max(base + 0.2, *[float(h_at(*(mid + along * u + normal * 0.5))) for u in (-1.5, 0, 1.5)])
                if grond > base + 1.6:  # helling: de gevel zit hier half in de grond
                    continue
                puien.setdefault(k, []).append((s0, s1))
                tl_ = T(*mid)["inst"]
                rij = [
                    round(float(mid[0]), 2),
                    round(grond, 2),
                    round(float(mid[1]), 2),
                    round(hoek, 3),
                    round(s1 - s0, 2),
                    round(min(fh, top - grond), 2),
                    soort_,
                    naam[:40],
                    streektaal,
                    round(top - grond, 2),
                ]
                tl_.setdefault("pui", []).append(rij)
                soorten[soort_] = soorten.get(soort_, 0) + 1
                # verharding tussen pui en stoep: voor een winkel ligt geen gras
                breed = (s1 - s0) / 2 + 0.3 if soort_ not in functies.HEEL else min(2.6, (s1 - s0) / 2)
                verder = dw - rw_pt[tree_r.query(mid)[1]] / 2 - 1.7
                if 0.4 < verder < 26:
                    uit_ = np.linspace(0, verder, max(2, int(verder / 1.6) + 2))
                    A, B = (mid + along * o * breed + normal * uit_[:, None] for o in (-1, 1))
                    side_roads.kleed("pavement", np.concatenate([A, B[::-1]]), np.array([0.74, 0.73, 0.71]))
                if dw < 75:
                    srng = np.random.default_rng(europa.key('stoep', oid, soort_))
                    for model, u, uit_, ruimte in functies.stoep(soort_, s1 - s0, srng):
                        q = mid + along * u + normal * (uit_ + 0.1)
                        if vrij(*q, ruimte):
                            draai = srng.uniform(-0.14, 0.14) + (math.pi / 2 if model == 'fietsenrek' else 0)
                            inst('eu_' + model, *q, 1.0, hoek + draai)
            for k in puien:  # ook naast en tussen de puien ligt stoep, geen reepje gras
                a, b, L, normal, _, dw = edges[k]
                verder = dw - rw_pt[tree_r.query((a + b) / 2)[1]] / 2 - 0.1
                if 0.4 < verder < 14:
                    along, uit_ = (b - a) / L, np.linspace(-0.05, verder, max(2, int(verder / 1.6) + 2))
                    A, B = (a + along * s + normal * uit_[:, None] for s in (-0.3, L + 0.3))
                    side_roads.kleed("pavement", np.concatenate([A, B[::-1]]), np.array([0.74, 0.73, 0.71]))
        # --- naambordjes: praktijk of kantoor aan huis, boerderij of villa met een eigen naam
        if werk.platen.get(bi) and dr < 110 and edges and top - base > 2.3:
            for k, naam, s, zaak in functies.platen(edges, werk.platen[bi], door_i, puien):
                a, b, L, normal, _, _ = edges[k]
                m = a + (b - a) / L * s
                y = base + 0.2 + min(2.86, top - base - 0.6)
                if float(h_at(*(m + normal * 0.5))) > y - 1.7:
                    continue
                breed = round(min(L - 0.3, 5.6 if area > 260 else 2.5), 2)
                T(*m)["inst"].setdefault("plaat", []).append(
                    [round(float(m[0]), 2), round(y, 2), round(float(m[1]), 2), round(math.atan2(*normal), 3), breed]
                    + [naam[:44], int(zaak)]
                )
                CHECK["naamborden"] = CHECK.get("naamborden", 0) + 1
        for k, (a, b, L, nrm2, facing, dw) in enumerate(edges):
            wall_samples.append(np.linspace(a, b, max(2, int(L) + 1)))
            # van ver: alleen ramen in gevels die vanaf de route te zien kunnen zijn
            zicht = detailed or np.dot(nrm2, [rx[ir] - cen[0], rz[ir] - cen[1]]) > -0.35 * dr
            if vorm:
                along = (b - a) / L
                blind = bij_buren(a + along * L * np.array([[0.2], [0.5], [0.8]]) + nrm2 * 0.45, bi).all()
                for u0, u1, laag, lijn in stukken[k]:
                    if u1 - u0 < 0.05:
                        continue
                    laag = max(laag, 0.4)
                    deur = k == door_i and u0 <= L / 2 <= u1
                    mooi = detailed and not blind and (facing or L > 4)
                    gevel(
                        out,
                        a + along * u0,
                        a + along * u1,
                        base,
                        base + 0.2 + laag,
                        nrm2,
                        st,
                        brng,
                        detailed=mooi,
                        street=facing,
                        door=deur,
                        puien=[(s0 - u0, s1 - u0) for s0, s1 in puien.get(k, ()) if s1 > u0 and s0 < u1],
                    )
                    dakvorm.geveltop(out, a, along, nrm2, base + 0.2, laag, lijn, st, ramen=mooi)
                    if not detailed and zicht and not blind:
                        CHECK["verre_ramen"] += buildings.ramen_ver(
                            out, a + along * u0, a + along * u1, base, base + 0.2 + laag, nrm2, st, slot
                        )
                continue
            blind = plan and vast and bij_buren(a + (b - a) * np.array([[0.2], [0.5], [0.8]]) + nrm2 * 0.35, bi).all()
            gevel(
                out,
                a,
                b,
                base + (0.2 if voet else 0),
                top,
                nrm2,
                st,
                brng,
                detailed=detailed and not blind and (facing or k == door_i or L > 4),
                street=facing,
                door=(k == door_i and not voet),
                puien=puien.get(k, ()),
            )
            if not detailed and zicht and not blind:
                CHECK["verre_ramen"] += buildings.ramen_ver(out, a, b, base, top, nrm2, st, slot)
        if hoven and not vorm:
            pandvorm.hofmuren(out, hoven, base + (0.2 if voet else 0), top, st, brng, gevel, detailed)
        if voet:
            pandvorm.sluitvlak(out, P, hoven, maaiveld + voet, 'stone', np.full(3, 0.47), False)
        rtint = np.clip(roofc * 1.15, 0.08, 0.95)  # de daktextuur is grijs (structuur), de kleur komt hiervandaan
        if not gable and not vorm and not (plan and europa.tag(t, 'roof:colour', 'roof:color')):
            rtint = np.clip(rtint * 0.62, 0.25, 0.62)  # platte daken: grijs grind/bitumen, nooit spierwit
        else:
            # vertexkleuren worden in de browser als lineair gelezen: zonder omrekenen worden pannen zalmroze/wit
            rtint = np.clip(np.power(rtint, 2.2) * 1.28, 0.03, 0.9)
            rtint = 0.86 * (0.78 * rtint + 0.22 * rtint.mean())  # verweerd: pannen zijn nooit knaloranje
        assen = None
        if plan and not vorm:
            box = cv2.boxPoints(rect).astype(float)
            if np.linalg.norm(box[1] - box[0]) > np.linalg.norm(box[2] - box[1]):
                box = np.roll(box, -1, axis=0)
            straat = edges[door_i][3] if door_i >= 0 else None
            dwars = {'across': True, 'along': False}.get(t.get('roof:orientation'))
            assen = kappen.dak(out, P, box, top, st, rtint, detailed, straat, dwars, hoven, pandvorm.dakrichting(t))
            if assen and plan.ontwerp.gebruik in bouwboek.GEBED:
                kappen.torens(assen, st, rtint, dr < 155)
        if assen:
            CHECK['bouwboek_daken'] = CHECK.get('bouwboek_daken', 0) + 1
        elif vorm:
            zone = st['zone']
            dakvorm.veilig(
                dakvorm.binnenmuren,
                out,
                vorm,
                base + 0.2,
                st,
                brng,
                ver=not detailed,
                facade=gevel,
            )
            heel = dakvorm.veilig(
                dakvorm.dak,
                out,
                vorm,
                base + 0.2,
                st,
                rtint,
                np.array([0.48, 0.5, 0.5]),
                brng,
                breed=0.0 if st['plain'] and area < 30 else 0.75 if zone == 'alpen' else 0.4,
                dicht=detailed,
                buur=lambda q, bi=bi: bij_buren(q, bi),
                zonnig=0.3 if zone in ('laagland', 'noordzee', 'midden', 'alpen') else 0.1,
            )
            if not heel:
                dakvorm.kaal_dak(out, vorm, base + 0.2, st, rtint)
            if dr < 150:
                dakvorm.veilig(dakvorm.opbouw_plat, out, vorm, base + 0.2, brng)
            CHECK["echte_daken"] = CHECK.get("echte_daken", 0) + 1
        elif plan or hoven:
            # Beschadigde kap of onbekend profiel. Binnenplaatsen en binnenhoeken blijven open.
            pandvorm.sluitvlak(out, P, hoven, top, st['roof'], rtint, True)
            CHECK['platte_terugval'] = CHECK.get('platte_terugval', 0) + 1
            if plan:
                kit.audit[-1]['kaart'].update(hoogte_m=round(float(top - maaiveld), 3), terugval='plat')
        elif gable:
            box = cv2.boxPoints(rect)
            e0, e1 = np.linalg.norm(box[1] - box[0]), np.linalg.norm(box[2] - box[1])
            if e0 > e1:  # box[0]->box[1] = korte zijde
                box = np.roll(box, -1, axis=0)
            pitch = st["pitch"]
            # dak nooit hoger dan ~1,1 × de gevel en hooguit 7 m (brede gebouwen kregen piramides van 12 m)
            half_w = float(min(e0, e1)) / 2
            rise_max = min(7.0, max(2.2, 1.1 * (top - base)))
            if half_w * math.tan(math.radians(pitch)) > rise_max:
                pitch = math.degrees(math.atan2(rise_max, max(half_w, 0.4)))
                st["pitch"] = pitch
            buildings.gable_roof(
                out,
                box.astype(float),
                top,
                pitch,
                st["roof"],
                rtint,
                st["wall"],
                st["tint"],
                brng,
                hip=st.get("hip", False),
            )
            if detailed and area / rect_area > 0.88:
                buildings.roof_detail(out, box.astype(float), top, st)
        else:
            tri = earcut.triangulate_float64(P.astype(np.float64), np.array([len(P)], np.uint32))
            if len(tri):
                arr = np.array([[P[i][0], top, P[i][1]] for i in tri])
                nr = flat_normals(arr)
                for kk in range(0, len(arr), 3):
                    if nr[kk, 1] < 0:
                        arr[[kk + 1, kk + 2]] = arr[[kk + 2, kk + 1]]
                flatcol = rtint if (t.get("roof:colour") or t.get("roof:color")) else np.array([0.48, 0.5, 0.5])
                out.tri(
                    st["roof"] if t.get("roof:material") else "eu_zink", list(arr), [(v[0], v[2]) for v in arr], flatcol
                )
                for a, b, L, nrm2, facing, dw in edges:  # dakrand
                    a3, b3 = np.array([a[0], 0, a[1]]), np.array([b[0], 0, b[1]])
                    buildings.Out.box(
                        out,
                        st["wall"],
                        (a3 + b3) / 2 + np.array([0, top + 0.2, 0]) - np.array([nrm2[0], 0, nrm2[1]]) * 0.12,
                        (b3 - a3) / max(L, 1e-6),
                        np.array([nrm2[0], 0, nrm2[1]]),
                        L,
                        0.45,
                        0.25,
                        st["tint"],
                    )
        if not voet and base > laagste - 0.05:  # sokkel tot in de grond, per gevel zo diep als nodig
            for a, b, L, nrm2, _, _ in edges:
                n3, t3 = np.array([nrm2[0], 0, nrm2[1]]), np.array([(b - a)[0], 0, (b - a)[1]]) / L
                m3 = np.array([(a + b)[0] / 2, 0, (a + b)[1] / 2])
                q = np.linspace(a, b, max(3, int(L / 2) + 1)) + nrm2 * 0.3
                bloot = base - float(np.min(h_at(q[:, 0], q[:, 1])))
                if bloot < -0.4:
                    continue
                hoog = max(0.3, bloot + 0.5)
                # een lage sokkel is van steen; is hij hoger, dan is het een souterrain in dezelfde muur
                mat, kl = ("stone", np.full(3, 0.62)) if bloot < 0.55 else (st["wall"], np.asarray(st["tint"]) * 0.88)
                out.box(mat, m3 + [0, base + 0.02 - hoog / 2, 0] - n3 * 0.1, t3, n3, L + 0.04, hoog, 0.28, kl)
                if bloot > 1.7 and L > 3 and detailed and not st["plain"]:
                    for u in np.arange(1.5, L - 1.0, 2.9):
                        w3 = np.array([a[0], base - 0.85, a[1]]) + t3 * u + n3 * 0.05
                        out.box("trim", w3, t3, n3, 0.96, 0.66, 0.05, st.get("trim", np.full(3, 0.9)))
                        out.box("glass", w3 + n3 * 0.02, t3, n3, 0.82, 0.52, 0.05, np.array([0.10, 0.12, 0.14]))
            CHECK["sokkels"] = CHECK.get("sokkels", 0) + 1
        for q in out.rook:
            T(q[0], q[2])["inst"].setdefault("rook", []).append(q)
        for m_, (pp, uu, cc) in out.d.items():
            if pp:
                tile["b"].setdefault(m_, ([], [], []))
                tile["b"][m_][0].append(np.array(pp))
                tile["b"][m_][1].append(np.array(uu))
                tile["b"][m_][2].append(np.array(cc))
        nb += 1

    ortho_img.clear()  # de daken zijn klaar

    # --- bomen, heggen
    prog("bomen en groen", 0.68)
    route_half = lambda i: rw_pt[i] / 2
    forest_id, scrub_id, park_id, res_id = (names.index(n) + 1 for n in ("forest", "scrub", "park", "residential"))
    ok_cells = mask & (block == 0) & (dist > half + 3)
    gz_, gx_ = np.gradient(H, CELL)
    N = np.dstack([-gx_, np.ones_like(H), -gz_])
    N /= np.linalg.norm(N, axis=2, keepdims=True)
    parcels.populate(ok_cells, dist, half, xs, zs, N, h_at, T, (rx, rz, rw_pt / 2, omit))
    edge_rng = np.random.default_rng(seed + 937)
    for ir in range(n_r):
        if omit[ir]:
            continue
        alpha = math.radians(float(rt.heading[ir]))
        for side in (-1, 1):
            gap = edge_rng.uniform(2.10, 4.35) + route_half(ir)
            x = rx[ir] + side * math.cos(alpha) * gap
            z = rz[ir] + side * math.sin(alpha) * gap
            ri, rj = round((z - zmin) / CELL), round((x - xmin) / CELL)
            if (
                land[ri, rj] in (res_id, water_id, names.index('industrial') + 1, names.index('pitch') + 1)
                or block[ri, rj]
            ):
                continue
            field = land[ri, rj] in (names.index('farmland') + 1, names.index('meadow') + 1)
            if edge_rng.random() > (0.76 if field else 0.4):
                continue
            kind = 'flowers' if field or edge_rng.random() < 0.54 else 'fern'
            inst('eu_' + kind, x, z, edge_rng.uniform(0.64, 1.27), edge_rng.random() * 6.28)
            parcels.placements[kind] += 1
    for cls_id, lam, kinds in (
        (forest_id, 2.15, ("tree", "conifer")),
        (scrub_id, 0.6, ("bush",)),
        (park_id, 0.25, ("tree",)),
        (res_id, 0.08, ("tree", "bush")),
    ):
        cells = np.argwhere((land == cls_id) & ok_cells)
        if not len(cells):
            continue
        far = dist[cells[:, 0], cells[:, 1]] > 140
        counts = rng.poisson(np.where(far, lam * 0.35, lam) * (CELL / 10.0) ** 2)
        for (i, j), cnt in zip(cells, counts):
            for _ in range(cnt):
                x = xs[j] + rng.uniform(0, CELL)
                z = zs[i] + rng.uniform(0, CELL)
                k = kinds[0] if len(kinds) == 1 or rng.random() > 0.25 else kinds[1]
                if cls_id == forest_id:
                    pid = parcel_ids[i, j]
                    rate = (
                        parcels.rate[pid]
                        if pid
                        else (0.71 if kit.zone(nidx[i, j]) in ("noords", "alpen", "baltisch") else 0.28)
                    )
                    k = "conifer" if rng.random() < rate else "tree"
                    if dist[i, j] < 65 and rng.random() < 0.34:
                        inst('bush', x + 2.6, z - 1.6, rng.uniform(0.53, 1.45), rng.random() * 6.28)
                # Preserve the seeded sequence for other props. Leave generic trees
                # to the viewer instead of baking in a lowland species everywhere.
                if k == "tree" and dist[i, j] < 95 and rng.random() < 0.54:
                    rng.integers(4)
                inst(k, x, z, rng.uniform(0.75, 1.3), rng.uniform(0, 6.28))
    # bosbodem dichtbij de weg: varens, omgevallen stammen, boomstronken (echte modellen als die er zijn)
    cells = np.argwhere((land == forest_id) & ok_cells & (dist < 60))
    for i, j in cells:
        for kind, lam in (("fern", 0.5), ("log", 0.04), ("stump", 0.06)):
            for _ in range(rng.poisson(lam * (CELL / 10.0) ** 2)):
                inst(
                    kind,
                    xs[j] + rng.uniform(0, CELL),
                    zs[i] + rng.uniform(0, CELL),
                    rng.uniform(0.7, 1.3),
                    rng.uniform(0, 6.28),
                )
    tagged = measured = 0
    for (la, lo), tags in zip(nodes["trees"], tree_tags):
        x, z = F.xz(la, lo)
        if tree_r.query([x, z])[0] > CORRIDOR:
            continue
        kind, scale, known = woodland.resolve(tags, rng.uniform(0.9, 1.3))
        hoek = rng.uniform(0, 6.28)
        boom = straatdelen.boom(tags)
        if boom and not known:
            kind = "bd_" + boom
            if boom == "leilinde":
                i = tree_r.query([x, z])[1]
                hoek = math.atan2(rx[i] - x, rz[i] - z)
        if inst(kind, x, z, scale, hoek):
            tagged += int(kind.startswith(('eu_', 'bd_')))
            measured += int(known)
    for pts in ways["rows"]:
        for a, b in zip(pts[:-1], pts[1:]):
            L = float(np.linalg.norm(b - a))
            for s in np.arange(0, L, 8.0):
                p = a + (b - a) * s / max(L, 1e-6)
                if tree_r.query(p)[0] < CORRIDOR:
                    inst("tree", p[0], p[1], rng.uniform(0.85, 1.2), rng.uniform(0, 6.28))
    for pts, kind in (
        [(p, "hedge") for p in ways["hedges"]]
        + [(p, "fence") for p in ways["fences"]]
        + [(p, "wall") for p in ways["walls"]]
    ):
        for a, b in zip(pts[:-1], pts[1:]):
            L = float(np.linalg.norm(b - a))
            if L < 0.5 or tree_r.query((a + b) / 2)[0] > CORRIDOR:
                continue
            # in stukken van hoogstens 8 m, elk op zijn eigen terreinhoogte (lange heggen gaan anders zweven)
            k = max(1, int(math.ceil(L / (3.0 if kind == "hedge" else 2.0))))  # hekken en muren in vakken van 2 m
            hoek = math.atan2(-(b - a)[1], (b - a)[0])
            if kind != "hedge":
                hoogtes = h_at(*np.linspace(a, b, k + 1).T)
                grens = straatdelen.GRENZEN.index(erfgrenzen.get(id(pts)) or '')
            for q in range(k):
                m = a + (b - a) * (q + 0.5) / k
                if kind == 'hedge':
                    inst(kind, m[0], m[1], L / k + 0.15, hoek)
                else:
                    # De hoogte op beide uiteinden loopt door bij het volgende deel.
                    h0, h1 = hoogtes[q : q + 2]
                    if inst(kind, m[0], m[1], L / k + 0.15, hoek):
                        rij = T(*m)['inst'][kind][-1]
                        rij[1] = round(float(h0 + h1) / 2, 3)
                        rij.extend([0, round(float(h1 - h0), 3), grens])

    # Straatbeelden: groen dat je op de foto's ziet maar dat (nog) niet in OSM staat
    spacing = woodland.Spacing()
    added = 0
    if side_left is not None:
        exist = []
        for tl in tiles.values():
            for k in (*woodland.KINDS, "bush", "hedge", "eu_hazel"):
                exist += [(p[0], p[2]) for p in tl["inst"].get(k, [])]
        kd_e = cKDTree(np.array(exist)) if exist else None
        for s in range(seg_n):
            i = min(n_r - 1, s * 10)
            hd = math.radians(float(rt.heading[i]))
            rvec = np.array([math.cos(hd), math.sin(hd)])  # rechts van de rijrichting in (x, z)
            for sv, sgn in ((side_left[s], -1), (side_right[s], 1)):
                off = route_half(i) + 3.0
                if sv.get("coverage", 0) < 0.24:
                    continue
                vh, vl = sv.get("veg_high", 0), sv.get("veg_low", 0)
                for k in range(2):
                    along = rng.uniform(0, 20)
                    j = min(n_r - 1, i + int(along / STEP))
                    base = np.array([rx[j], rz[j]])
                    if vh > 0.3 and rng.random() < vh * 1.2:
                        p = base + sgn * rvec * (off + rng.uniform(2.5, 7))
                        ci0, cj0 = int((p[1] - zmin) / CELL), int((p[0] - xmin) / CELL)
                        if not (0 <= ci0 < block.shape[0] and 0 <= cj0 < block.shape[1]):
                            continue
                        if block[ci0, cj0] or land[ci0, cj0] in (water_id, names.index("farmland") + 1):
                            continue
                        if (kd_e is None or kd_e.query(p)[0] > 7) and spacing.accept(*p, 7):
                            if inst("tree", *p, rng.uniform(0.8, 1.25), rng.uniform(0, 6.28)):
                                added += 1
                    elif vl > 0.3 and vh < 0.2 and k == 0:
                        p = base + sgn * rvec * (off + 0.8)
                        ci0, cj0 = int((p[1] - zmin) / CELL), int((p[0] - xmin) / CELL)
                        if not (0 <= ci0 < block.shape[0] and 0 <= cj0 < block.shape[1]):
                            continue
                        if block[ci0, cj0] or land[ci0, cj0] in (water_id, names.index("farmland") + 1):
                            continue
                        if (kd_e is None or kd_e.query(p)[0] > 5) and spacing.accept(*p, 5):
                            if inst("hedge", *p, 9.0, -hd + math.pi / 2):
                                added += 1

    # --- objecten: kaartobjecten uit eigen bronnen en OSM-lantaarnpalen
    prog("objecten", 0.8)
    # Same sign or street furniture may occur in multiple observations.
    objs = catalog_nodes + mapped
    # Lokale straatbeelden kunnen een nauwkeuriger klasse hebben dan het generieke pictogram.
    objs = [
        dict(o, kind='bd_bord_' + bord)
        if o['kind'].startswith('sign') and (bord := straatdelen.herken(o.get('value', '')))
        else o
        for o in objs
    ]
    matched = {}
    kind_by_tag = {'bench': 'bench', 'post_box': 'mailbox', 'bicycle_parking': 'rack'}
    objs += [{"kind": "lamp", "lat": a, "lon": b} for a, b in nodes["lamps"]]
    gemeten_lampen = [F.xz(a, b) for a, b in nodes["lamps"]]
    lampen = straatdelen.lantaarnplekken(
        ways["roads"],
        np.stack([rx, rz], 1),
        rw_pt,
        per_pt(road_lit),
        per_pt(road_urban).astype(bool),
        huizen,
        gemeten_lampen,
        per_pt(road_naam),
    )
    CHECK["lantaarns"] = len(lampen)
    for x, z, soort, naam in lampen:
        la, lo = F.latlon(x, z)
        objs.append(dict(kind='lamp', lat=float(la), lon=float(lo), weg=soort, naam=naam))
    objs += [{"kind": "bench", "lat": a, "lon": b} for a, b in nodes["benches"]]
    objs += [{"kind": "bin", "lat": a, "lon": b} for a, b in nodes["bins"]]
    objs += [{"kind": "trafficlight", "lat": a, "lon": b} for a, b in nodes["signals"]]
    n_obj = 0
    for o in objs:
        x, z = F.xz(o["lat"], o["lon"])
        x, z = float(x), float(z)
        d, i = tree_r.query([x, z])
        if d > 60:
            continue
        key = kind_by_tag.get(o.get('tags', {}).get('amenity'), o['kind'])
        if key != 'catalog':
            if key.startswith('bd_bord_'):
                key = ('bord', key)
            elif key.startswith('sign'):
                key = (key, o.get('value', ''))
            cell = (math.floor(x / 3), math.floor(z / 3))
            if any(
                (x - a) ** 2 + (z - b) ** 2 < 6.25
                for u in (-1, 0, 1)
                for v in (-1, 0, 1)
                for a, b in matched.get((key, cell[0] + u, cell[1] + v), [])
            ):
                continue
            matched.setdefault((key, *cell), []).append((x, z))
        # niet op de weg zelf: naar de berm schuiven
        hd = math.radians(float(rt.heading[i]))
        rvec = np.array([math.cos(hd), math.sin(hd)])  # rechts van de rijrichting in (x, z)
        side = np.sign(np.dot([x - rx[i], z - rz[i]], rvec)) or 1
        if d < route_half(i) + 0.8:
            x, z = rx[i] + rvec[0] * side * (route_half(i) + 1.2), rz[i] + rvec[1] * side * (route_half(i) + 1.2)
        rot = -hd + (0 if side > 0 else math.pi)  # rechts: naar de aankomende fietser gericht
        if o['kind'] == 'catalog':
            random_node = np.random.default_rng(europa.key('node', o['id']))
            asset = kit.catalog.pick(
                'node', random_node, o['tags'], kit.observe(i * STEP, 'right' if side > 0 else 'left')
            )
            if asset:
                inst('eu_' + asset, x, z, 1.0, math.atan2(rx[i] - x, rz[i] - z))
                n_obj += 1
            continue
        if o["kind"].startswith('bd_') or o["kind"] == 'lamp':
            soort = o['kind']
            if soort == 'lamp':
                j = min(len(road_hw) - 1, int(i * STEP // 20))
                soort = 'bd_' + straatdelen.armatuur(
                    kit.zone(i), o.get('weg') or road_hw[j], road_urban[j], o.get('naam', road_naam[j]), int(i * STEP)
                )
                hoek = math.atan2(-rvec[0] * side, -rvec[1] * side)
            elif soort.startswith('bd_bord_'):
                hoek = rot
                try:
                    richting = float(o.get('tags', {}).get('direction', ''))
                    if math.isfinite(richting):
                        hoek = math.radians(180 - richting)
                except (TypeError, ValueError):
                    pass
            else:
                hoek = math.atan2(rx[i] - x, rz[i] - z)
            r = 1.0 if soort == 'bd_gemaal' else 0.48 if soort in ('bd_stroom', 'bd_wegkast', 'bd_dorpstap') else 0.29
            if vrij(x, z, r) and not len(_bboom.query(_punten([x, z]).buffer(r), predicate="intersects")):
                if inst(soort, x, z, 1.0, hoek):
                    n_obj += 1
            continue
        extra = []
        if o["kind"].startswith("sign"):
            v = o.get("value", "")
            num = next((p for p in v.replace("--", "-").split("-") if p.isdigit()), "")
            extra = [int(num) if num else 0]
        inst(o["kind"], x, z, rot, *extra)
        n_obj += 1

    # schoolpleinen, speeltuinen, vee, molens, hoogspanning en fietsknooppunten (functies.py)
    weiden = [(p, landtags.get(id(p), ({}, 0))) for p, c, lijn in ways["land"] if c == "meadow" and not lijn]
    n_obj += functies.terrein(werk, inst, vrij, h_at, T, tree_r, footprints, weiden, (rx, rz, rw_pt, rt.heading))
    # water, bruggen, spoor, sportvelden, campings, monumenten en erven (omgeving.py)
    n_om, spoor = om.plaats(
        inst,
        vrij,
        h_at,
        T,
        tree_r,
        footprints,
        blds,
        (rx, rz, road_y, rw_pt, rt.heading),
        side_roads._strip,
    )
    n_obj += n_om

    # --- wegmeubilair buiten de bebouwde kom: reflectorpaaltjes, vangrails bij afgronden, rotsblokken op steile hellingen.
    #     Vangrails, keermuren en brugleuningen zijn doorlopende lijnen (reling.py).
    prog("vangrails en bermpaaltjes", 0.81)
    lijnen = reling.Tekenaar(T)
    CHECK["kades"] = int(om.kademuren(lijnen, h_at, KADE_LIFT)) if om.kades else 0
    weg_ = bodem.weg
    n_post = n_rock = n_wall = 0
    bergen = buildings.region(F.lat0, F.lon0, float(np.median(rt.ele))) in ("alps", "med")
    nederland = streektaal == "nl"
    kom_ = per_pt(road_urban).astype(bool)
    soort_ = per_pt(np.array(road_hw))
    vrij_ = ~kom_ & ~omit & ~brug
    hw_ = rw_pt / 2
    # vangrail: in de bergen langs elke afgrond, in het laagland alleen langs doorgaande wegen op een hoog talud
    grote_weg = np.isin(soort_, ("trunk", "primary", "secondary", "tertiary")) & (rw_pt >= 5.0)
    osm_rail = [(*reling.los(p), railtypen[id(p)]) for p in ways["rails"] if len(p) >= 2]
    kd_rail = cKDTree(np.concatenate([p for p, _, _ in osm_rail])) if osm_rail else None
    langs = {}
    for sgn in (-1, 1):
        n2 = np.stack([-weg_.tng[:, 1], weg_.tng[:, 0]], 1) * sgn
        op = lambda af: weg_.P + n2 * (hw_[:, None] + af)
        h1, h2 = (bodem.raster(op(af)) for af in (6.0, 11.0))
        if bergen:
            afgrond = (hw_ >= 2.0) & ((road_y - h1 > 0.9) | (road_y - h2 > 2.0))
        else:
            afgrond = grote_weg & ((road_y - h1 > 1.6) | (road_y - h2 > 3.0))
        p = op(0.75)
        zijweg = side_roads.on_road(p[:, 0], p[:, 1], 0.5)
        rail = vrij_ & afgrond & ~zijweg & (weg_.rand(p)[0] > 0.5)
        if kd_rail is not None:
            rail &= kd_rail.query(p)[0] > 6
        for a, b in reling.stukken(rail, 12, 8):
            if zijweg[a:b].any():
                continue
            lijnen.vangrail(*reling.langs_route(weg_, a, b, sgn, 0.75, lambda q, i: road_y[i] - 0.04))
        # helling omhoog naast de weg: natuurstenen keermuur (in Nederland heeft een helling geen muur maar een grastalud)
        rise = bodem.raster(op(5.0)) - road_y
        muur = vrij_ & (hw_ >= 1.8) & (rise > (1.4 if bergen else 2.2)) & ~zijweg & (weg_.rand(op(1.3))[0] > 0.6)
        for a, b in reling.stukken(muur & (not nederland), 8, 4):
            hoog = np.clip(0.55 + gaussian_filter1d(rise[a:b], 4.0, mode="nearest") * 0.32, 0.8, 2.6)
            lijnen.muur(*reling.langs_route(weg_, a, b, sgn, 0.9, lambda q, i: road_y[i]), hoog)
            n_wall += int(b - a)
        langs[sgn] = rail | (muur & (not nederland))
    for P, n2, soort in osm_rail:
        e = weg_.rand(P)[0]
        goed = (e > 0.35) & (e < 160) & ~side_roads.on_road(P[:, 0], P[:, 1], 0.2)
        for a, b in reling.stukken(goed, 5, 0):
            kant = np.sign(((P[a:b] - weg_.P[weg_.rand(P[a:b])[1]]) * n2[a:b]).sum(1).mean()) or 1.0
            lijnen.vangrail(np.stack([P[a:b, 0], h_at(P[a:b, 0], P[a:b, 1]), P[a:b, 1]], 1), n2[a:b] * kant, soort)
    # brugleuning: over de hele brug, iets doorgetrokken
    groen = np.array([0.24, 0.35, 0.29]) if nederland else np.array([0.45, 0.47, 0.49])
    for d0, d1 in bruggen:
        a, b = max(0, int(d0 / STEP) - 1), min(n_r, int(d1 / STEP) + 2)
        if b - a >= 3 and not omit[a:b].all():
            L, buiten = reling.langs_route(weg_, a, b, 1, 0, lambda q, i: road_y[i])
            L[:, [0, 2]] = weg_.P[a:b]
            soort = reling.brugtype(ways["roads"], L[len(L) // 2, [0, 2]])
            lijnen.brugdek(L, buiten, weg_.rw[a:b] / 2 + 0.12)
            for sgn in (-1, 1):
                lijnen.brug(*reling.langs_route(weg_, a, b, sgn, 0.12, lambda q, i: road_y[i]), groen, soort)

    def _doos(mat, m, langs_, dwars, l, h, b, kleur):
        o = buildings.Out()
        o.box(mat, m, langs_, dwars, l, h, b, kleur, True)
        _bij(T(m[0], m[2]), o)

    om.bruggen.bouw(lijnen, _doos, om.peil, groen)
    n_rail = int(lijnen.meters)
    for i in range(0, n_r, 2):  # elke 4 m
        if kom_[i] or omit[i]:
            continue
        hd = math.radians(float(rt.heading[i]))
        rv = np.array([math.cos(hd), math.sin(hd)])
        hw = float(hw_[i])
        for sgn in (-1, 1):
            # reflectorpaaltjes om de 50 m (zoals in Duitsland, Oostenrijk, Frankrijk, Italië)
            if hw >= 2.2 and int(rt.dist[i]) % 50 < 4 and not langs[sgn][i]:
                p = np.array([rx[i], rz[i]]) + sgn * rv * (hw + 0.7)
                inst("delineator", p[0], p[1], -hd + (math.pi / 2 if sgn > 0 else -math.pi / 2))
                n_post += 1
        # rotsblokken: waar het terrein naast de weg steil is
        if i % 6 == 0:
            for sgn in (-1, 1):
                off = hw + rng.uniform(3, 30)
                p = np.array([rx[i], rz[i]]) + sgn * rv * off
                h0, hx, hz = h_at([p[0], p[0] + 1.5, p[0]], [p[1], p[1], p[1] + 1.5])
                slope = math.hypot(hx - h0, hz - h0) / 1.5
                if slope > 0.55 and rng.random() < min(0.8, slope - 0.4):
                    inst("rock", p[0], p[1], rng.uniform(0.5, 2.2) * (1 + slope * 0.4), rng.uniform(0, 6.28))
                    n_rock += 1
    log_extra = {"guardrails": n_rail, "delineators": n_post, "rocks": n_rock, "walls": n_wall}

    # --- achter de start staat de camera: geen boom ervoor
    terug_ = np.array([rx[0] - rx[min(8, len(rx) - 1)], rz[0] - rz[min(8, len(rz) - 1)]])
    terug_ = terug_ / max(1e-6, float(np.hypot(*terug_)))
    camera = np.array([rx[0], rz[0]]) + terug_ * np.arange(-6, 15, 2.0)[:, None]

    # --- niets op een zijweg: planten, hekken, muurtjes en vangrails die eroverheen staan vallen weg
    for tl in tiles.values():
        for kind, items in tl["inst"].items():
            if not items or not isinstance(items, list) or kind in ("pui", "plaat", "kabel", "knoop"):
                continue
            a = np.array([[p[0], p[2]] for p in items], float)
            big = kind in ("tree", "conifer") or kind in woodland.KINDS
            marge = np.array([max(0.9 if big else 0.35, _straal(kind, p[3:])) for p in items])
            hit = side_roads.on_road(a[:, 0], a[:, 1], marge)
            if kind in ("hedge", "fence", "wall"):  # lange stukken: ook de uiteinden
                L = np.array([p[3] / 2 for p in items], float)
                ang = np.array([p[4] if len(p) > 4 else 0 for p in items], float)
                for sg in (-0.9, 0.9):
                    hit |= side_roads.on_road(a[:, 0] + sg * L * np.cos(ang), a[:, 1] - sg * L * np.sin(ang), 0.1)
            hit |= om.in_water(kind, a[:, 0], a[:, 1])
            if big or kind == "bush" or kind.startswith("bd_"):
                hit |= np.hypot(a[:, None, 0] - camera[:, 0], a[:, None, 1] - camera[:, 1]).min(1) < (6.5 if big else 3)
            if hit.any():
                CHECK["objects_removed"] += int(hit.sum())
                tl["inst"][kind] = [p for p, h in zip(items, hit) if not h]

    canopy_n = bronnen.canopy(lib / 'boomhoogte', F, tiles)
    # --- wegschrijven
    prog("tegels schrijven", 0.9)
    index = []
    for key, tl in tiles.items():
        meshes = []
        if key in terrain_parts:
            pos, nrm, col, idx = terrain_parts[key]
            meshes.append(
                {
                    "name": "terrain",
                    "pos": pos,
                    "nrm": nrm,
                    "col": col,
                    "idx": idx,
                    "uv": parcels.uv(pos, xmin, zmin, CELL),
                }
            )
        for name in (*SURFACES, "water", "walls", "roofs"):
            items = tl[name]
            if not items:
                continue
            if name == "walls":
                pos = np.concatenate([w[0] for w in items])
                uv = np.concatenate([w[1] for w in items])
                col = np.concatenate([np.tile(w[2], (len(w[0]), 1)) for w in items])
                meshes.append({"name": "walls", "pos": pos, "nrm": flat_normals(pos), "col": col, "uv": uv})
            else:
                pos = np.concatenate([w[0] for w in items])
                col = np.concatenate([np.broadcast_to(w[1], (len(w[0]), 3)) for w in items])
                if (
                    name in SURFACES or name == "water"
                ):  # alle wegdriehoeken met de voorkant omhoog (anders zijn ze onzichtbaar: donkere gaten)
                    tri = pos.reshape(-1, 3, 3)
                    ny_ = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])[:, 1]
                    flip = ny_ < 0
                    tri[flip] = tri[flip][:, [0, 2, 1]]
                    pos = tri.reshape(-1, 3)
                m_ = {
                    "name": name,
                    "pos": pos,
                    "nrm": flat_normals(pos) if name == "roofs" else np.tile([0, 1, 0], (len(pos), 1)),
                    "col": col,
                }
                if name == "roofs" and ortho_ok.get(key, "s2cloudless") != "s2cloudless":
                    # scherpe luchtfoto: het echte dak er van bovenaf op
                    m_["uv"] = np.stack([(pos[:, 0] - key[0] * TILE) / TILE, (pos[:, 2] - key[1] * TILE) / TILE], 1)
                meshes.append(m_)
        for m_, (pp, uu, cc) in tl["b"].items():
            # Bij een vierkant schilddak vallen beide uiteinden van de nok samen.
            # Laat dan de driehoeken zonder oppervlakte weg, ook na afronding naar GLB-precisie.
            pos = np.concatenate(pp).astype(np.float32)
            tri = pos.astype(np.float64).reshape(-1, 3, 3)
            cross = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            lengths = np.linalg.norm(cross, axis=1)
            valid = lengths > 1e-8
            if not np.any(valid):
                continue
            take = np.repeat(valid, 3)
            norms = np.repeat(cross[valid] / lengths[valid, None], 3, axis=0)
            meshes.append(
                {
                    "name": f"b_{m_}",
                    "pos": pos[take],
                    "nrm": norms,
                    "col": np.concatenate(cc)[take],
                    "uv": np.concatenate(uu)[take],
                }
            )
        tid = f"{key[0]}_{key[1]}"
        if meshes:
            write_glb(out_dir / "tiles" / f"{tid}.glb", optimize_meshes(meshes))
        (out_dir / "tiles" / f"{tid}.json").write_text(
            json.dumps(tl["inst"], separators=(",", ":"), default=gewoon), "utf-8"
        )
        index.append(
            {
                "id": tid,
                "x": key[0] * TILE,
                "z": key[1] * TILE,
                "glb": bool(meshes),
                "ortho": key in ortho_ok,
                "ortho_hr": ortho_ok.get(key, "s2cloudless") != "s2cloudless",
                "n": {k: len(v) for k, v in tl["inst"].items()},
            }
        )
    far, verte_n = False, 0
    (out_dir / "verte.pts").unlink(missing_ok=True)
    if far_dem is not None:
        prog("bergen in de verte", 0.97)
        try:
            from .far import TONE_VERSION as FAR_TONE, build_far

            from . import verteland

            gebruik, vlak = None, []
            try:
                gebruik = verteland.Landgebruik(F, rx, rz, out_dir / "cache") or None
            except Exception as e:
                print("Landgebruik in de verte overgeslagen:", e)
            rr, rc = np.nonzero(mask & (dist > CORRIDOR - 8) & (dist <= CORRIDOR + CELL))
            far = build_far(
                F,
                rx,
                rz,
                Y0,
                far_dem,
                out_dir / "far.glb",
                ortho=ortho,
                inner=CORRIDOR,
                rand=(xs[rc[::3]], zs[rr[::3]], H[rr, rc][::3]),
                vloer=(xmin, zmin, CELL, _laagste(H, mask)),
                land=gebruik,
                vlak=vlak,
            )
            if vlak:
                prog("bomen en dorpen in de verte", 0.985)
                echte = [
                    (*p[:4], float(k in ("conifer", "eu_spruce", "eu_pine", "eu_fir", "eu_larch")))
                    for tl in tiles.values()
                    for k in woodland.KINDS
                    for p in tl["inst"].get(k, ())
                ]
                streek = kit.zone(n_r // 2)
                daar = (
                    verteland.buiten(
                        gebruik,
                        vlak[0],
                        rx,
                        rz,
                        streek,
                        lambda y: (
                            np.clip((y + Y0 - 300) / 900, 0, 0.85) if streek != "noords" else np.full(len(y), 0.7)
                        ),
                        np.random.default_rng(11),
                    )
                    if gebruik
                    else np.zeros((0, 8))
                )
                verte_n = verteland.schrijf(out_dir / "verte.pts", daar, verteland.binnen(echte, verre_huizen))
        except Exception as e:
            print("Verre omgeving mislukt:", e)

    def _place_signs():
        """Plaatsnaambord bij het binnenrijden en het verlaten van een dorp: lange stukken bebouwde kom langs de route
        + de dichtstbijzijnde OSM-plaatsnaam."""
        if not nodes["places"]:
            return []
        u = np.array(road_urban, int)
        # kleine gaten dichten en korte stukjes weglaten
        runs, k = [], 0
        while k < len(u):
            if u[k]:
                j = k
                while j < len(u) and (u[j] or (j + 15 < len(u) and u[j : j + 15].any())):
                    j += 1
                if (j - k) * 20 >= 150:
                    runs.append((k * 20, j * 20))
                k = j
            else:
                k += 1
        pl = [(F.xz(np.array([la]), np.array([lo])), nm, kind) for la, lo, nm, kind in nodes["places"]]
        out = []
        for d0, d1 in runs:
            for d, kind in ((max(5.0, d0 - 10.0), 0), (min(float(rt.dist[-1]) - 5, d1 + 5.0), 1)):
                i = int(np.clip(np.searchsorted(rt.dist, d), 0, n_r - 1))
                best = min(pl, key=lambda q: math.hypot(float(q[0][0][0]) - rx[i], float(q[0][1][0]) - rz[i]))
                dist_ = math.hypot(float(best[0][0][0]) - rx[i], float(best[0][1][0]) - rz[i])
                if dist_ < 2500:
                    out.append([round(d, 1), best[1], kind])
        return out

    def _on_route(pts):
        """Punten (lat, lon) die op de route liggen -> afstanden langs de route (m), gesorteerd."""
        out = []
        for la, lo in pts:
            x, z = F.xz(np.array([la]), np.array([lo]))
            dd, j = tree_r.query([float(x[0]), float(z[0])])
            if dd < rw_pt[j] / 2 + 2.5:
                out.append(round(float(rt.dist[j]), 1))
        out = sorted(set(out))
        return [d for k, d in enumerate(out) if k == 0 or d - out[k - 1] > 8]

    sources = dict(
        osmSpecies=tagged,
        osmTreeHeights=measured,
        photoGreen=added,
        localPhotos=len(local_photos),
        localObjects=len(mapped),
        canopy=canopy_n,
        dtm=valid_dtm,
        heights=sum(x['heightSource'] not in ('OSM', 'model') for x in kit.audit),
    )
    audit = dict(
        sources=sources,
        buildings=kit.audit,
        fields=[
            dict(osm=int(oid), type=k, source=source, angle=round(float(a), 3))
            for k, oid, a, rate, source, seed, f in parcels.items[1:]
        ],
    )
    (out_dir / "keuzes.json").write_text(json.dumps(audit, separators=(",", ":"), default=gewoon), "utf-8")
    ao = velden.ambient(out_dir / "contact.png", xmin, zmin, xmax, zmax, footprints, tiles)
    materials = sorted({m for tl in tiles.values() for m in tl["b"] if m.startswith("eu_")})
    revision = str((out_dir / "contact.png").stat().st_mtime_ns)
    eu = dict(
        sources=sources,
        ao=ao,
        materials=materials,
        revision=revision,
        **kit.report(),
        crops=dict(parcels.counts),
        placements=dict(parcels.placements),
        copernicus=sum(p[4] == "CTY" for p in parcels.items),
    )
    world = {
        "version": 6,
        "built": {
            "app": _app_version(),
            "date": __import__("time").strftime("%Y-%m-%d %H:%M"),
            "backtracks_m": float(getattr(route, "backtracks_removed", 0.0)),
        },
        "profileV2": report(rt.dist, road_y),
        "europa": eu,
        "far": bool(far),
        "verte": verte_n,  # aantal dingen in verte.pts (verteland.py)
        "far_ortho": far if isinstance(far, list) else False,
        "far_tone": FAR_TONE if isinstance(far, list) else 0,
        "grid": {"x0": float(xmin), "z0": float(zmin), "cell": CELL},
        "name": route.name,
        "length": float(rt.dist[-1]),
        "tile": TILE,
        "origin": {"lat": F.lat0, "lon": F.lon0, "ele": Y0},
        "route": {
            "step": STEP,
            "x": np.round(rx, 2).tolist(),
            "z": np.round(rz, 2).tolist(),
            "y": np.round(road_y, 4).tolist(),
        },
        **({"omit": omit.astype(int).tolist()} if omit.any() else {}),
        "region": reg,
        "land": streektaal,
        "road": {
            "step": 20,
            "width": np.round(road_w, 1).tolist(),
            "w2": np.round(rw_pt, 2).tolist(),  # breedte per routepunt, met geleidelijke overgangen
            "soort": road_hw,
            "dicht": _dichtheid(rx, rz, seg_n, huizen),  # 0 = buitengebied, 1 = stad: voor drukte op straat
            "vlak": 1,  # stoep, stoeprand en berm zitten in de tegels (straatvlak.py)
            "color": np.round(road_c, 3).tolist(),
            "marking": road_mark.tolist(),
            "lane": road_lane.tolist(),
            "lane_red": streektaal == "nl",
            "names": [[s * 20, n] for s, n in enumerate(road_naam) if n != (road_naam[s - 1] if s else None)],
            "urban": road_urban,
            "crossings": _on_route(nodes["crossings"]),
            "bumps": _on_route(nodes["bumps"]),
            "junctions": road_junc,
            "armen": armen,  # straten waar verkeer vandaan komt, met de voorrangsregel
            # stukken route zonder eigen strepen: daar kruist of volgt ze een andere weg, en die heeft zijn eigen strepen
            "kruis": [[round(float(rt.dist[a]) - 1, 1), round(float(rt.dist[b]) + 1, 1)] for a, b in side_roads.kruis],
            "places": _place_signs(),
        },
        "spoor": spoor,
        "let_op": _let_op(
            np.stack([rx, rz], 1),
            [("brug", (rx[int(a / STEP)], rz[int(a / STEP)]), 5) for a, _ in bruggen]
            + [("brug van een zijweg", b["P"].mean(0), 60) for b in om.bruggen.lijst]
            + [("overweg", p, 12) for p in om.overwegen]
            + [("begraafplaats", P.mean(0), 90) for P, _ in om.graven]
            + [(naam, p, 45) for naam, p in bijzonder_bij]
            + [("kruising", (rx[i], rz[i]), 5) for i in (int(min(n_r - 1, q["d"] / STEP)) for q in armen)],
            STEP,
        ),
        "tiles": index,
        "stats": {
            "europa": eu,
            "tiles": len(index),
            "buildings": nb,
            "objects": n_obj,
            "photo_green": added,
            **log_extra,
            "check": CHECK,
            "functies": soorten,
            "gebouwtypen": typen,
            "echte_gebouwen": echt,
            "trees": int(sum(t["n"].get(k, 0) for t in index for k in woodland.KINDS)),
            "street_photos": has_photos,
            "ortho_tiles": len(ortho_ok),
        },
    }
    (out_dir / "world.json").write_text(json.dumps(world, separators=(",", ":"), default=gewoon), "utf-8")
    prog("klaar", 1.0)
    return world["stats"]
