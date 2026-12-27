"""Kaartlaag voor de ronde minimap, afgeleid uit de gebouwde wereld zelf.

Werkt voor elke wereld (eigen routes, Domaso, de Europa-proefritten): leest de tegels (wegen, gebouwen,
terrein) en de boomposities, rastert ze op 2 m en zet ze om in eenvoudige veelhoeken. Zo klopt de kaart
altijd met wat je in 3D ziet, ook als de wereld met de hand is bijgewerkt.

Uitvoer map2d.json:
  {"v": 2, "areas": [[soort, [ring, ...]], ...], "buildings": [ring, ...], "roads": [[ring, ...], ...]}
  soort: 'w' water, 'g' bos.  ring = platte lijst x, z (wereldcoördinaten, meters).
  Wegen en vlakken hebben gaten (binnenringen): tekenen met 'evenodd'.
  Uit OpenStreetMap (als de cache van de bouw er is) daarbij, zoals Google Maps:
  "lines": [[klasse, platte lijst x, z]]   hoofdwegen als lijn (1 = snelweg/primair, 2 = secundair, 3 = tertiair)
  "labels": [[x, z, naam, soort, hoek]]   soort: city/town/village/hamlet/suburb/... of 'street' (hoek in radialen)
"""

from __future__ import annotations

import json
import struct
from pathlib import Path

import cv2
import numpy as np

RES = 2.0  # meter per rasterpunt
WATER = np.array([0.20, 0.38, 0.52])
FOREST = np.array([0.22, 0.36, 0.16])
VERSIE = 2  # 2 (15.13): geen gaten meer in het water
_CT = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}
_NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def read_glb(path: Path) -> dict[str, list[tuple]]:
    """Minimale GLB-lezer (zonder meshopt): {meshnaam: [(posities, kleuren of None, indices of None), ...]}."""
    b = path.read_bytes()
    jl = struct.unpack_from("<I", b, 12)[0]
    J = json.loads(b[20 : 20 + jl])
    off = 20 + jl
    bl = struct.unpack_from("<I", b, off)[0]
    bin_ = memoryview(b)[off + 8 : off + 8 + bl]

    def acc(i):
        a = J["accessors"][i]
        bv = J["bufferViews"][a["bufferView"]]
        dt = np.dtype(_CT[a["componentType"]])
        n = _NC[a["type"]]
        o = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = bv.get("byteStride")
        if stride and stride != dt.itemsize * n:
            raw = np.frombuffer(bin_, np.uint8, stride * (a["count"] - 1) + dt.itemsize * n, o)
            arr = np.lib.stride_tricks.as_strided(raw.view(dt), (a["count"], n), (stride, dt.itemsize)).copy()
        else:
            arr = np.frombuffer(bin_, dt, a["count"] * n, o).reshape(a["count"], n)
        if a.get("normalized"):
            arr = arr.astype(np.float32) / np.iinfo(dt).max
        return arr if n > 1 else arr[:, 0]

    out: dict[str, list[tuple]] = {}
    for m in J.get("meshes", []):
        for pr in m["primitives"]:
            at = pr["attributes"]
            if "POSITION" not in at or "KHR_draco_mesh_compression" in pr.get("extensions", {}):
                continue
            out.setdefault(m.get("name", ""), []).append(
                (
                    acc(at["POSITION"]),
                    acc(at["COLOR_0"]) if "COLOR_0" in at else None,
                    acc(pr["indices"]) if "indices" in pr else None,
                )
            )
    return out


def zelfde_kleur(c, kleur, marge):
    """Is dit de kleur van water of bos? De bouw maakt elk punt tot een kwart lichter of donkerder; dan blijft de verhouding
    tussen rood, groen en blauw gelijk. Alleen op de kleur zelf letten gaf gaten in het Comomeer die op eilanden leken."""
    n = np.linalg.norm(kleur)
    lengte = np.linalg.norm(c, axis=1)
    richting = c / np.maximum(lengte, 1e-6)[:, None]
    return (np.linalg.norm(richting - kleur / n, axis=1) < marge / n) & (lengte > 0.68 * n) & (lengte < 1.35 * n)


def _opp(r) -> float:
    q = np.asarray(r, float).reshape(-1, 2)
    return abs(float(np.dot(q[:, 0], np.roll(q[:, 1], -1)) - np.dot(np.roll(q[:, 0], -1), q[:, 1]))) / 2


def zonder_gaten(kaart: dict, eiland: float = 30000.0) -> dict:
    """Een kaart van voor 15.13 herstellen: gaten in het water kleiner dan drie hectare waren geen eilanden. De tegels zijn
    dan al ingepakt, dus opnieuw meten kan niet meer."""
    for soort, ringen in kaart.get("areas", []):
        if soort == "w":
            ringen[1:] = [r for r in ringen[1:] if _opp(r) >= eiland]
    kaart["v"] = VERSIE
    return kaart


def _tris(P, I):
    idx = np.arange(len(P)) if I is None else np.asarray(I, np.int64)
    idx = idx[: len(idx) // 3 * 3].reshape(-1, 3)
    return idx


def _rings(mask: np.ndarray, x0: float, z0: float, eps: float, min_area: float, holes: bool):
    """Raster -> veelhoeken (met gaten). min_area in m²."""
    mode = cv2.RETR_CCOMP if holes else cv2.RETR_EXTERNAL
    cs, hier = cv2.findContours(mask, mode, cv2.CHAIN_APPROX_SIMPLE)
    if not cs:
        return []
    hier = hier[0]
    px_area = min_area / RES / RES

    def ring(c):
        c = cv2.approxPolyDP(c, eps, True).reshape(-1, 2).astype(np.float64)
        if len(c) < 3:
            return None
        xz = np.column_stack([x0 + (c[:, 0] + 0.5) * RES, z0 + (c[:, 1] + 0.5) * RES])
        return np.round(xz * 2) / 2

    feats = []
    for i, c in enumerate(cs):
        if holes and hier[i][3] >= 0:
            continue  # binnenring: hoort bij zijn buitenring
        if cv2.contourArea(c) < px_area:
            continue
        r = ring(c)
        if r is None:
            continue
        rs = [r.ravel().tolist()]
        if holes:
            k = hier[i][2]
            while k >= 0:
                if cv2.contourArea(cs[k]) >= px_area * 0.5:
                    h = ring(cs[k])
                    if h is not None:
                        rs.append(h.ravel().tolist())
                k = hier[k][0]
        feats.append(rs)
    return feats


_PLACE_RANK = {"city": 0, "town": 1, "village": 2, "suburb": 3, "hamlet": 4, "neighbourhood": 5, "locality": 6}
_ROAD_CLS = {"motorway": 1, "trunk": 1, "primary": 1, "secondary": 2, "tertiary": 3}


def osm_layers(W: dict, elements: list, places: list | None = None) -> tuple[list, list]:
    """Hoofdweglijnen en namen (plaatsen, straten) in wereldcoördinaten."""
    o = W.get("origin") or {}
    lat0, lon0 = float(o.get("lat", 0)), float(o.get("lon", 0))
    kx = 6371000.0 * np.pi / 180 * np.cos(np.radians(lat0))
    kz = 6371000.0 * np.pi / 180

    def xz(lat, lon):
        return (lon - lon0) * kx, -(lat - lat0) * kz

    lines, labels, seen = [], [], set()
    for el in list(elements or []) + list(places or []):
        t = el.get("tags") or {}
        if el.get("type") == "node" and t.get("place") in _PLACE_RANK and t.get("name"):
            k = ("p", t["name"])
            if k in seen:
                continue
            seen.add(k)
            x, z = xz(el["lat"], el["lon"])
            labels.append([round(float(x), 1), round(float(z), 1), t["name"], t["place"], 0])
        elif el.get("type") == "way" and t.get("highway") and "geometry" in el:
            g = np.array([[q["lat"], q["lon"]] for q in el["geometry"]])
            if len(g) < 2:
                continue
            x, z = xz(g[:, 0], g[:, 1])
            hw = t["highway"].replace("_link", "")
            if hw in _ROAD_CLS:
                lines.append([_ROAD_CLS[hw], np.round(np.column_stack([x, z]).ravel(), 1).tolist()])
            nm = t.get("name") or t.get("ref")
            seg = np.hypot(np.diff(x), np.diff(z))
            if (
                nm
                and seg.sum() > 60
                and hw not in ("footway", "path", "steps", "cycleway", "service", "track", "bridleway")
            ):
                c = np.concatenate([[0], np.cumsum(seg)])
                m = c[-1] / 2
                i = int(np.clip(np.searchsorted(c, m) - 1, 0, len(seg) - 1))
                f = (m - c[i]) / max(seg[i], 1e-6)
                cx, cz = x[i] + (x[i + 1] - x[i]) * f, z[i] + (z[i + 1] - z[i]) * f
                k = ("s", nm, int(cx // 400), int(cz // 400))  # één label per straat per 400 m
                if k in seen:
                    continue
                seen.add(k)
                labels.append(
                    [
                        round(float(cx), 1),
                        round(float(cz), 1),
                        nm,
                        "street",
                        round(float(np.arctan2(z[i + 1] - z[i], x[i + 1] - x[i])), 3),
                    ]
                )
    return lines, labels


def build_map2d(
    world_dir: Path, write: bool = True, osm_cache: Path | None = None, places_cache: Path | None = None
) -> dict:
    """Maakt de kaart voor de minimap uit de gebouwde tegels zelf, zodat kaart en wereld altijd gelijk zijn.
    OpenStreetMap geeft alleen de namen en de grote wegen erbuiten."""
    world_dir = Path(world_dir)
    W = json.loads((world_dir / "world.json").read_text("utf-8"))
    T = float(W.get("tile", 500))
    tiles = W.get("tiles", [])
    if not tiles:
        return {"v": VERSIE, "areas": [], "buildings": [], "roads": []}
    x0 = min(t["x"] for t in tiles) - 2 * RES
    z0 = min(t["z"] for t in tiles) - 2 * RES
    x1 = max(t["x"] for t in tiles) + T + 2 * RES
    z1 = max(t["z"] for t in tiles) + T + 2 * RES
    nx, nz = int(np.ceil((x1 - x0) / RES)), int(np.ceil((z1 - z0) / RES))
    roads = np.zeros((nz, nx), np.uint8)
    blds = np.zeros((nz, nx), np.uint8)
    water = np.zeros((nz, nx), np.uint8)
    forest = np.zeros((nz, nx), np.uint8)
    trees = np.zeros((nz // 5 + 1, nx // 5 + 1), np.float32)  # bomen per 10 m
    lake = None
    lario = W.get("lario") or {}
    if lario.get("global", {}).get("Battello"):  # Comomeer: boten liggen op het waterpeil
        lake = float(np.median([b[1] for b in lario["global"]["Battello"]]))

    def fill(img, P, idx):
        if not len(idx):
            return
        q = np.round((P[:, [0, 2]] - [x0, z0]) / RES * 8).astype(np.int32)  # 3 bits subpixel
        cv2.fillPoly(img, list(q[idx]), 1, lineType=cv2.LINE_8, shift=3)

    for t in tiles:
        f = world_dir / "tiles" / f"{t['id']}.glb"
        if t.get("glb") and f.exists():
            try:
                g = read_glb(f)
            except Exception:
                g = {}
            for name, prims in g.items():
                for P, C, I in prims:
                    idx = _tris(P, I)
                    if name in ("roads", "tracks", "setts"):
                        fill(roads, P, idx)
                    elif name == "water":
                        fill(water, P, idx)
                    elif name.startswith("b_"):
                        fill(blds, P, idx)
                    elif name == "terrain" and C is not None:
                        c = C[:, :3]
                        w = zelfde_kleur(c, WATER, 0.07)
                        if lake is not None:
                            w |= P[:, 1] < lake + 0.4
                        fo = zelfde_kleur(c, FOREST, 0.045)
                        fill(water, P, idx[w[idx].all(1)])
                        fill(forest, P, idx[fo[idx].all(1)])
        j = world_dir / "tiles" / f"{t['id']}.json"
        if j.exists():
            try:
                inst = json.loads(j.read_text("utf-8"))
            except Exception:
                inst = {}
            for k in ("tree", "conifer", "bush"):
                a = np.asarray(inst.get(k) or [], np.float64)
                if a.ndim == 2 and len(a):
                    ci = np.clip(((a[:, 0] - x0) / (5 * RES)).astype(int), 0, trees.shape[1] - 1)
                    ri = np.clip(((a[:, 2] - z0) / (5 * RES)).astype(int), 0, trees.shape[0] - 1)
                    np.add.at(trees, (ri, ci), 1.0)

    # bos: dichte boomgroepen + donkergroen terrein; geen losse bomen langs de weg
    dens = cv2.GaussianBlur(trees, (0, 0), 1.2)
    wood = cv2.resize((dens > 0.9).astype(np.uint8), (nx, nz), interpolation=cv2.INTER_NEAREST)
    forest = ((forest | wood) & (1 - water)).astype(np.uint8)
    k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    forest = cv2.morphologyEx(cv2.morphologyEx(forest, cv2.MORPH_CLOSE, k5), cv2.MORPH_OPEN, k5)
    water = cv2.morphologyEx(water, cv2.MORPH_CLOSE, k5)
    roads = cv2.morphologyEx(roads, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))

    areas = [["w", r] for r in _rings(water, x0, z0, 1.5, 400, True)]
    areas += [["g", r] for r in _rings(forest, x0, z0, 1.5, 1500, True)]
    out = {
        "v": VERSIE,
        "res": RES,
        "areas": areas,
        "buildings": [r[0] for r in _rings(blds, x0, z0, 0.6, 12, False)],
        "roads": _rings(roads, x0, z0, 0.7, 20, True),
    }
    try:
        els = (
            json.loads(Path(osm_cache).read_text("utf-8"))["elements"] if osm_cache and Path(osm_cache).exists() else []
        )
        pls = (
            json.loads(Path(places_cache).read_text("utf-8"))["elements"]
            if places_cache and Path(places_cache).exists()
            else []
        )
        out["lines"], out["labels"] = osm_layers(W, els, pls)
        if not out["labels"]:  # geen OSM-cache (Domaso): namen van de plaatsnaamborden
            R = W["route"]
            for d, nm, kind in (W.get("road") or {}).get("places") or []:
                if kind == 0 and not any(l[2] == nm for l in out["labels"]):
                    i = min(len(R["x"]) - 1, int(d / R["step"]) + 150)  # ± 300 m de kom in
                    out["labels"].append([R["x"][i], R["z"][i], nm, "village", 0])
    except Exception as exc:  # kaart zonder namen is beter dan geen kaart
        print("Kaartnamen overgeslagen:", exc)
        out["lines"], out["labels"] = [], []
    if write:
        (world_dir / "map2d.json").write_text(json.dumps(out, separators=(",", ":")), "utf-8")
    return out


if __name__ == "__main__":
    import sys
    import time

    for d in sys.argv[1:]:
        t0 = time.time()
        m = build_map2d(Path(d))
        size = (Path(d) / "map2d.json").stat().st_size
        print(
            d,
            f"{time.time() - t0:.1f}s",
            len(m["roads"]),
            "wegen",
            len(m["buildings"]),
            "gebouwen",
            sum(a[0] == "w" for a in m["areas"]),
            "water",
            sum(a[0] == "g" for a in m["areas"]),
            "bos",
            f"{size / 1e6:.2f} MB",
        )
