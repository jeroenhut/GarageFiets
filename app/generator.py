"""Routes zoeken: rondjes (op lengte, weinig heen-en-weer), bekende klimmen en Strava-segmenten."""

from __future__ import annotations

import math
import time

import httpx
import numpy as np

from .route import haversine, route_from_coords, to_local_xy

BROUTER = "https://brouter.de/brouter"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
OVERPASS = "https://overpass-api.de/api/interpreter"
UA = {"User-Agent": "Garagefiets/1.0 (persoonlijke fietsapp)"}


def brouter(points: list[list[float]], profile: str = "fastbike", client: httpx.Client | None = None) -> list:
    """points: [[lon, lat], ...] -> coords [[lon, lat, ele], ...]"""
    c = client or httpx.Client(timeout=60)
    try:
        r = c.get(
            BROUTER,
            params={
                "lonlats": "|".join(f"{p[0]:.6f},{p[1]:.6f}" for p in points),
                "profile": profile,
                "alternativeidx": 0,
                "format": "geojson",
            },
        )
        r.raise_for_status()
        return r.json()["features"][0]["geometry"]["coordinates"]
    finally:
        if client is None:
            c.close()


def overlap_pct(coords) -> float:
    """Hoeveel van de route over dezelfde weg terugkomt (heen-en-weer is saai)."""
    rt = route_from_coords(coords).resample(40)
    lat0, lon0 = float(rt.lat[0]), float(rt.lon[0])
    x, y = to_local_xy(rt.lat, rt.lon, lat0, lon0)
    n = len(x)
    dup = 0
    for i in range(n):
        far = np.abs(np.arange(n) - i) > 12  # > ~500 m verderop in de route
        if np.any(far & (np.hypot(x - x[i], y - y[i]) < 20)):
            dup += 1
    return 100.0 * dup / max(n, 1)


def _offset(lat, lon, dist_m, bearing_deg):
    b = math.radians(bearing_deg)
    dlat = dist_m * math.cos(b) / 111320
    dlon = dist_m * math.sin(b) / (111320 * math.cos(math.radians(lat)))
    return lat + dlat, lon + dlon


def generate_loops(
    lat: float, lon: float, km: float, profile: str = "fastbike", directions: int = 8, route_fn=brouter, progress=None
) -> list[dict]:
    """Probeer rondjes in alle windrichtingen; geef de beste 3: lengte dicht bij het doel, weinig heen-en-weer."""
    target = km * 1000
    out = []
    for k in range(directions):
        theta = k * 360 / directions
        r = target / (2 * math.pi) / 1.25  # wegen zijn ~25% langer dan de cirkel
        coords = None
        for _attempt in range(2):
            clat, clon = _offset(lat, lon, r, theta)
            wps = [[lon, lat]]
            for j in (1, 2, 3):
                la, lo = _offset(clat, clon, r, theta + 180 + 90 * j)
                wps.append([lo, la])
            wps.append([lon, lat])
            try:
                coords = route_fn(wps, profile)
            except Exception:
                coords = None
                break
            L = route_from_coords(coords).length
            if abs(L - target) / target < 0.12:
                break
            r *= target / max(L, 1)
        if progress:
            progress(k + 1, directions)
        if not coords:
            continue
        rt = route_from_coords(coords)
        ov = overlap_pct(coords)
        climb = float(sum(max(0, b - a) for a, b in zip(rt.ele[:-1], rt.ele[1:])))
        score = -0.5 * ov - 40 * abs(rt.length - target) / target
        out.append(
            {
                "direction": theta,
                "coords": coords,
                "length": rt.length,
                "climb": round(climb),
                "overlap": round(ov, 1),
                "score": round(score, 1),
            }
        )
    out.sort(key=lambda o: -o["score"])
    return out[:3]


# ------------------------------------------------------------------ bekende klimmen
# Opgezocht via OpenStreetMap: 'street' = de klim is een straat met die naam (bergop georiënteerd),
# 'a2b' = van dorp naar top. Controleer altijd even op de kaart.
CLIMBS = [
    {
        "id": "cauberg",
        "name": "Cauberg",
        "region": "Zuid-Limburg",
        "kind": "street",
        "street": "Cauberg",
        "near": "Valkenburg, Nederland",
    },
    {
        "id": "keutenberg",
        "name": "Keutenberg",
        "region": "Zuid-Limburg",
        "kind": "street",
        "street": "Keutenberg",
        "near": "Schin op Geul, Nederland",
    },
    {
        "id": "gulperberg",
        "name": "Gulperberg",
        "region": "Zuid-Limburg",
        "kind": "street",
        "street": "Gulperbergweg",
        "near": "Gulpen, Nederland",
    },
    {
        "id": "camerig",
        "name": "Camerig",
        "region": "Zuid-Limburg",
        "kind": "street",
        "street": "Camerig",
        "near": "Epen, Nederland",
    },
    {
        "id": "eyserbosweg",
        "name": "Eyserbosweg",
        "region": "Zuid-Limburg",
        "kind": "street",
        "street": "Eyserbosweg",
        "near": "Eys, Nederland",
    },
    {
        "id": "posbank",
        "name": "Posbank",
        "region": "Veluwezoom",
        "kind": "a2b",
        "from": "Rheden, Nederland",
        "to": "Posbank, Rheden",
    },
    {
        "id": "holterberg",
        "name": "Holterberg",
        "region": "Salland",
        "kind": "street",
        "street": "Holterbergweg",
        "near": "Holten, Nederland",
    },
    {
        "id": "vamberg",
        "name": "VAM-berg",
        "region": "Drenthe",
        "kind": "a2b",
        "from": "Wijster, Nederland",
        "to": "VAM-berg, Wijster",
    },
    {
        "id": "koppenberg",
        "name": "Koppenberg",
        "region": "Vlaanderen",
        "kind": "street",
        "street": "Koppenberg",
        "near": "Melden, België",
    },
    {
        "id": "paterberg",
        "name": "Paterberg",
        "region": "Vlaanderen",
        "kind": "street",
        "street": "Paterberg",
        "near": "Kluisbergen, België",
    },
    {
        "id": "kapelmuur",
        "name": "Muur van Geraardsbergen",
        "region": "Vlaanderen",
        "kind": "street",
        "street": "Kapelmuur",
        "near": "Geraardsbergen, België",
    },
    {
        "id": "alpe-dhuez",
        "name": "Alpe d'Huez",
        "region": "Franse Alpen",
        "kind": "a2b",
        "from": "Le Bourg-d'Oisans, France",
        "to": "Alpe d'Huez, Huez, France",
    },
    {
        "id": "galibier",
        "name": "Col du Galibier (Valloire)",
        "region": "Franse Alpen",
        "kind": "a2b",
        "from": "Valloire, France",
        "to": "Col du Galibier",
    },
    {
        "id": "ventoux",
        "name": "Mont Ventoux (Bédoin)",
        "region": "Provence",
        "kind": "a2b",
        "from": "Bédoin, France",
        "to": "Mont Ventoux, Bédoin",
    },
    {
        "id": "tourmalet",
        "name": "Col du Tourmalet (Luz)",
        "region": "Pyreneeën",
        "kind": "a2b",
        "from": "Luz-Saint-Sauveur, France",
        "to": "Col du Tourmalet",
    },
    {
        "id": "stelvio",
        "name": "Passo dello Stelvio (Prato)",
        "region": "Italiaanse Alpen",
        "kind": "a2b",
        "from": "Prato allo Stelvio, Italia",
        "to": "Passo dello Stelvio",
    },
]


def geocode(q: str, client: httpx.Client) -> tuple[float, float]:
    """Zoekt een plaatsnaam op bij Nominatim (OpenStreetMap). -> (breedtegraad, lengtegraad)"""
    r = client.get(NOMINATIM, params={"q": q, "format": "json", "limit": 1}, headers=UA)
    r.raise_for_status()
    js = r.json()
    if not js:
        raise ValueError(f"Niet gevonden: {q}")
    time.sleep(1.0)  # Nominatim: max 1 verzoek per seconde
    return float(js[0]["lat"]), float(js[0]["lon"])


def _street_ends(name: str, lat: float, lon: float, client: httpx.Client):
    """Begin en eind van een straat, als [lon, lat]. Nodig om van een klim met alleen een straatnaam een route te
    maken."""
    q = f'[out:json][timeout:60];way(around:3000,{lat},{lon})["highway"]["name"="{name}"];out geom;'
    r = client.post(OVERPASS, data={"data": q}, headers=UA)
    r.raise_for_status()
    ways = [[(p["lon"], p["lat"]) for p in w["geometry"]] for w in r.json().get("elements", []) if "geometry" in w]
    if not ways:
        raise ValueError(f"Straat '{name}' niet gevonden in OpenStreetMap")
    pts = [p for w in ways for p in w]
    # de twee punten die het verst uit elkaar liggen = begin en eind van de straat
    best, ends = -1, (pts[0], pts[-1])
    for i in range(0, len(pts), max(1, len(pts) // 60)):
        for j in range(i + 1, len(pts), max(1, len(pts) // 60)):
            d = float(haversine(pts[i][1], pts[i][0], pts[j][1], pts[j][0]))
            if d > best:
                best, ends = d, (pts[i], pts[j])
    return [list(ends[0]), list(ends[1])]


def climb_route(c: dict, profile: str = "fastbike", route_fn=brouter) -> list:
    """Route over een klim uit CLIMBS, altijd in de richting bergop. `route_fn` is te vervangen in een test."""
    with httpx.Client(timeout=60) as cl:
        if c["kind"] == "street":
            lat, lon = geocode(c["near"], cl)
            a, b = _street_ends(c["street"], lat, lon, cl)
        else:
            la1, lo1 = geocode(c["from"], cl)
            la2, lo2 = geocode(c["to"], cl)
            a, b = [lo1, la1], [lo2, la2]
    coords = route_fn([a, b], profile)
    if len(coords[0]) > 2 and coords[-1][2] < coords[0][2]:  # bergop rijden
        coords = route_fn([b, a], profile)
    return coords


# ------------------------------------------------------------------ Strava-segment


def decode_polyline(s: str) -> list[tuple[float, float]]:
    """Google encoded polyline -> [(lat, lon)]"""
    out, i, lat, lon = [], 0, 0, 0
    while i < len(s):
        vals = []
        for _ in range(2):
            shift = res = 0
            while True:
                b = ord(s[i]) - 63
                i += 1
                res |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            vals.append(~(res >> 1) if res & 1 else res >> 1)
        lat += vals[0]
        lon += vals[1]
        out.append((lat / 1e5, lon / 1e5))
    return out


def segment_route(polyline: str, profile: str = "fastbike", route_fn=brouter) -> list:
    """Volg het segment met BRouter via tussenpunten (om de ~400 m) voor hoogte en wegaansluiting."""
    pts = decode_polyline(polyline)
    rt = route_from_coords([[lo, la] for la, lo in pts])
    n = int(min(28, max(2, rt.length // 400 + 1)))
    ds = np.linspace(0, rt.length, n)
    wps = [[float(np.interp(d, rt.dist, rt.lon)), float(np.interp(d, rt.dist, rt.lat))] for d in ds]
    return route_fn(wps, profile)
