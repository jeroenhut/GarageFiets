"""Luchtfoto's / satellietbeeld als textuur voor het terrein en de bergen in de verte.

Per land de beste vrije bron (hoge resolutie luchtfoto), anders overal Sentinel-2 cloudless (10 m, EOX).
Tegels worden in de cache bewaard. Dicht langs de route hoge resolutie, de verre omgeving grof.
"""

from __future__ import annotations

import math
import threading
from pathlib import Path

import cv2
import httpx
import numpy as np

# (naam, bbox (west, zuid, oost, noord), url-sjabloon, max zoom)
SOURCES = [
    (
        "pdok",
        (3.2, 50.7, 7.3, 53.7),
        "https://service.pdok.nl/hwh/luchtfotorgb/wmts/v1_0/Actueel_orthoHR/EPSG:3857/{z}/{x}/{y}.jpeg",
        19,
    ),
    (
        "ign",
        (-5.2, 42.3, 8.25, 51.1),
        "https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=ORTHOIMAGERY.ORTHOPHOTOS&STYLE=normal&TILEMATRIXSET=PM&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}&FORMAT=image/jpeg",
        19,
    ),  # Frankrijk (vasteland)
    (
        "ign",
        (8.5, 41.3, 9.6, 43.1),
        "https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=ORTHOIMAGERY.ORTHOPHOTOS&STYLE=normal&TILEMATRIXSET=PM&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}&FORMAT=image/jpeg",
        19,
    ),  # Corsica
    (
        "swisstopo",
        (5.9, 45.8, 10.5, 47.8),
        "https://wmts.geo.admin.ch/1.0.0/ch.swisstopo.swissimage/default/current/3857/{z}/{x}/{y}.jpeg",
        19,
    ),
    (
        "basemap.at",
        (9.5, 46.4, 17.2, 49.0),
        "https://maps.wien.gv.at/basemap/bmaporthofoto30cm/normal/google3857/{z}/{y}/{x}.jpeg",
        19,
    ),
    (
        "pnoa",
        (-9.5, 35.8, 4.5, 43.9),
        "https://www.ign.es/wmts/pnoa-ma?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=OI.OrthoimageCoverage&STYLE=default&TILEMATRIXSET=GoogleMapsCompatible&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}&FORMAT=image/jpeg",
        19,
    ),  # Spanje, Mallorca, Canarische Eil. niet
    # Bing-luchtfoto's via je Cesium ion-account (asset 2): wereldwijd, vaak de scherpste in Europa
    ("bing", (-180, -85, 180, 85), None, 19),
    # wereldwijd scherpe luchtfoto's (Italië, Spanje, ...); bronvermelding: Esri, Maxar, Earthstar Geographics
    (
        "esri",
        (-180, -85, 180, 85),
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        19,
    ),
    (
        "s2cloudless",
        (-180, -85, 180, 85),
        "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2020_3857/default/g/{z}/{y}/{x}.jpg",
        15,
    ),
]
FOTO = 1  # verhoog dit als dezelfde plek voortaan een andere foto moet geven; dan worden oude foto's niet hergebruikt
UA = {"User-Agent": "Garagefiets/9 (prive gebruik)"}


def _merc(lat, lon, z):
    n = 2**z
    lat = np.clip(lat, -85, 85)
    return (lon + 180) / 360 * n, (1 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2 * n


# bronnen die in een gebied geen beelden hebben (404 buiten hun land): onthouden per halve graad,
# over alle tegels en bouwstappen heen, zodat we het niet steeds opnieuw proberen (en melden)
DEAD_AREAS: set[tuple[str, int, int]] = set()


def _area(src, lat, lon):
    return (src[0], int(math.floor(lat * 2)), int(math.floor(lon * 2)))


def leeg(img: np.ndarray) -> np.ndarray:
    """Waar staat er niets op deze foto? Voorbij de landsgrens geeft een bron geen fout, maar een wit of zwart vlak."""
    laag, hoog = img.min(2), img.max(2)
    m = ((laag >= 250) | (hoog <= 3)).astype(np.uint8)
    if m.mean() < 0.02:
        return np.zeros(m.shape, bool)
    m = cv2.dilate(cv2.erode(m, np.ones((5, 5), np.uint8)), np.ones((9, 9), np.uint8)) > 0  # los wit (een dak) blijft
    return m if m.mean() >= 0.02 else np.zeros(m.shape, bool)


class Ortho:
    """Luchtfoto's van de beste gratis bron per land, als vakjes van 256 beeldpunten. Heeft een bron hier niets, dan
    vult de volgende aan."""

    def __init__(self, cache: Path | None, fetch=None):
        self.cache = cache
        self.fetch = fetch or self._fetch
        self.client = None
        self.slot = threading.Lock()
        self.tiles: dict = {}
        self.dead: set[str] = set()
        self.wit: dict = {}  # (bron, x, y op zoom 13) -> aantal lege foto's; bij 12 slaan we de bron daar over
        self.last_src = ""  # bron die het meeste van de laatste foto gaf
        self.zuiver = False  # kwam die laatste foto helemaal uit de beste bron?
        self._here = None
        self._bing = None

    def bronnen(self, lat, lon) -> list:
        """De bronnen die dit punt dekken en nog antwoorden, de beste eerst."""
        return [
            s
            for s in SOURCES
            if s[0] not in self.dead
            and _area(s, lat, lon) not in DEAD_AREAS
            and s[1][0] <= lon <= s[1][2]
            and s[1][1] <= lat <= s[1][3]
        ]

    def source(self, lat, lon):
        return next(iter(self.bronnen(lat, lon)), None)

    def _heel(self, haal, src, z, x, y) -> tuple[np.ndarray | None, str]:
        """Eén vakje foto. Is het (deels) leeg, dan vult de volgende bron het aan (15.16): langs een landsgrens was het land aan de
        overkant tot en met 15.15 wit. -> (beeld, bron die het meeste gaf)"""
        n = 2**z
        lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 0.5) / n))))
        rij = self.bronnen(lat, (x + 0.5) / n * 360 - 180)
        rij = [src, *rij[rij.index(src) + 1 :]] if src in rij else [src]
        eerste = beeld = gat = None
        naam = ""
        for s in rij:
            cel = (s[0], x >> (z - 13), y >> (z - 13)) if z > 13 else None
            if z > s[3] or self.wit.get(cel, 0) >= 12:
                continue
            t = haal(s, z, x, y)
            if t is None:
                continue
            m = leeg(t)
            vol = float(m.mean())
            if cel:
                self.wit[cel] = self.wit.get(cel, 0) + 1 if vol > 0.98 else -(10**9)
            eerste = t if eerste is None else eerste
            if vol > 0.98:
                continue
            if beeld is None:
                beeld, gat, naam = t.copy(), m, s[0]
            else:
                if t.shape != beeld.shape:
                    t = cv2.resize(t, beeld.shape[1::-1], interpolation=cv2.INTER_AREA)
                    m = cv2.resize(m.astype(np.uint8), beeld.shape[1::-1], interpolation=cv2.INTER_NEAREST) > 0
                if gat.mean() > 0.5:
                    naam = s[0]
                nu = gat & ~m
                beeld[nu], gat = t[nu], gat & m
            if not gat.any():
                break
        return (beeld, naam) if beeld is not None else (eerste, src[0] if eerste is not None else "")

    def _bing_url(self, z, x, y):
        """Bing Aerial via Cesium ion: eenmalig de sleutel en het adres-sjabloon ophalen."""
        if self._bing is None:
            from app import config

            sh = config.shared()
            tok = (sh.get("world3d") or {}).get("ion_token") or (sh.get("unreal") or {}).get("ion_token", "")
            if not tok:
                raise RuntimeError("geen Cesium ion-token")
            ep = self.client.get("https://api.cesium.com/v1/assets/2/endpoint", params={"access_token": tok})
            ep.raise_for_status()
            o = ep.json()["options"]
            meta = self.client.get(
                f"{o['url'].rstrip('/')}/REST/v1/Imagery/Metadata/Aerial",
                params={"key": o["key"], "uriScheme": "https"},
            )
            meta.raise_for_status()
            res = meta.json()["resourceSets"][0]["resources"][0]
            self._bing = (res["imageUrl"], res.get("imageUrlSubdomains") or ["t0"])
        tpl, subs = self._bing
        q = "".join(str(((x >> i) & 1) + 2 * ((y >> i) & 1)) for i in range(z - 1, -1, -1))
        return (
            tpl.replace("{subdomain}", subs[(x + y) % len(subs)]).replace("{quadkey}", q).replace("{culture}", "nl-NL")
        )

    def _fetch(self, src, z, x, y):
        """Eén vakje foto, uit de cache of van internet. Mag een fout geven; `_tile` vangt die op."""
        p = self.cache / src[0] / f"{z}_{x}_{y}.jpg" if self.cache else None
        if p is not None and p.exists():
            data = p.read_bytes()
        else:
            with self.slot:
                self.client = self.client or httpx.Client(timeout=30, headers=UA, follow_redirects=True)
            url = self._bing_url(z, x, y) if src[0] == "bing" else src[2].format(z=z, x=x, y=y)
            r = self.client.get(url)
            r.raise_for_status()
            if r.headers.get("X-VE-Tile-Info") == "no-tile":  # Bing: hier geen beeld
                raise RuntimeError("404 geen tegel")
            data = r.content
            if p is not None:
                p.parent.mkdir(parents=True, exist_ok=True)
                deel = p.with_name(f"{p.name}.{threading.get_ident()}")  # nooit een half bestand laten lezen
                deel.write_bytes(data)
                deel.replace(p)
        img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError("geen beeld")
        return img

    def _tile(self, src, z, x, y):
        """Eén vakje foto, of None na een fout. Geeft een bron zes keer niets en nooit iets goeds, dan slaan we hem
        verder over."""
        key = (src[0], z, x, y)
        if key not in self.tiles:
            if len(self.tiles) > 400:
                self.tiles.pop(next(iter(self.tiles)))
            try:
                self.tiles[key] = self.fetch(src, z, x, y)
            except Exception as e:
                self.tiles[key] = None
                fails = sum(1 for k, v in self.tiles.items() if k[0] == src[0] and v is None)
                if fails >= 6 and not any(v is not None for k, v in self.tiles.items() if k[0] == src[0]):
                    self.dead.add(src[0])
                    msg = str(e).split("\n")[0][:60]
                    if not any(d[0] == src[0] for d in DEAD_AREAS):
                        print(f"Luchtfoto's: {src[0]} heeft hier geen beelden ({msg}); volgende bron.")
                    if self._here:
                        DEAD_AREAS.add(_area(src, *self._here))
        return self.tiles[key]

    def _zoom(self, src, lat, m_per_px):
        return int(np.clip(round(math.log2(156543 * math.cos(math.radians(lat)) / max(m_per_px, 0.1))), 8, src[3]))

    def vooruit(self, vakken, m_per_px, tegelijk=8):
        """Foto's alvast ophalen naar de cache, op de achtergrond. vakken: [((lat, lon), (lat, lon))], twee hoeken.
        Fouten geven niets: render() haalt wat ontbreekt gewoon zelf op, en kiest zo nodig een andere bron."""
        if self.cache is None or self.fetch != self._fetch:
            return None
        from concurrent.futures import ThreadPoolExecutor

        nodig = {}
        for (la0, lo0), (la1, lo1) in vakken:
            lat, lon = (la0 + la1) / 2, (lo0 + lo1) / 2
            src = self.source(lat, lon)
            if src is None:
                continue
            z = self._zoom(src, lat, m_per_px)
            (xa, xb), (ya, yb) = (sorted(v) for v in zip(_merc(la0, lo0, z), _merc(la1, lo1, z)))
            for x in range(int(xa), int(xb) + 1):
                for y in range(int(ya), int(yb) + 1):
                    if not (self.cache / src[0] / f"{z}_{x}_{y}.jpg").exists():
                        nodig[src[0], z, x, y] = src
        mis = {}

        def haal(taak):
            naam, z, x, y = taak
            if mis.get(naam, 0) >= 12:  # deze bron doet het hier niet
                return
            fout = []

            def een(s, *plek):
                try:
                    return self._fetch(s, *plek)
                except Exception:
                    fout.append(s[0])
                    return (
                        np.ones((8, 8, 3), np.uint8) * 128
                    )  # niet meteen bij een andere bron vragen: render() probeert het nog

            self._heel(een, nodig[taak], z, x, y)
            mis[naam] = mis.get(naam, 0) + 1 if naam in fout else 0

        def werk():
            with ThreadPoolExecutor(tegelijk) as pool:
                list(pool.map(haal, nodig))

        t = threading.Thread(target=werk, daemon=True)
        t.start()
        return t

    def render(self, lat: np.ndarray, lon: np.ndarray, m_per_px: float) -> np.ndarray | None:
        """Beeld op een raster van lat/lon-punten (H, W). Zoom volgt uit de gewenste resolutie."""
        clat, clon = float(np.mean(lat)), float(np.mean(lon))
        self._here = (clat, clon)
        self.zuiver = False
        beste = self.source(clat, clon)
        for _ in range(len(SOURCES)):
            src = self.source(clat, clon)
            if src is None:
                return None
            z = self._zoom(src, clat, m_per_px)
            got = np.zeros(lat.shape, bool)
            out, van = np.zeros((*lat.shape, 3), np.uint8), {}
            for key, plek, fx, fy in _vakken(lat, lon, z):
                t, naam = self._heel(self._tile, src, z, *key)
                if t is None:
                    continue
                sz = t.shape[0]
                stuk = _uitsnede(t, (fx - key[0]) * sz, (fy - key[1]) * sz)
                out[plek] = stuk
                got[plek] = True
                van[naam] = van.get(naam, 0) + stuk.size // 3
            if got.mean() > 0.9:
                self.last_src = max(van, key=van.get)
                self.zuiver = bool(got.all()) and list(van) == [beste[0]]
                return out
            if src[0] in self.dead:
                continue
            self.last_src = src[0]
            return out if got.mean() > 0.5 else None
        return None


def _vakken(lat, lon, z: int):
    """Welk stuk van het raster komt uit welk vakje foto? Geeft ((x, y), plek in het raster, fx, fy); fx en fy zijn de plek op
    de wereldkaart, in vakjes.

    Een wereldtegel ligt recht op het noorden: de lengtegraad hangt alleen van de kolom af en de breedtegraad van de rij. Dan
    is elk stuk een rechthoek (sinds 15.17, ruim drie keer zo snel). Voor elk ander raster wordt per vakje gezocht."""
    if lat.ndim == 2 and (lat == lat[:, :1]).all() and (lon == lon[:1]).all():
        fx, fy = (
            _merc(np.full(lon.shape[1], lat[0, 0]), lon[0], z)[0],
            _merc(lat[:, 0], np.full(len(lat), lon[0, 0]), z)[1],
        )

        def stroken(v):
            vak = np.floor(v).astype(int)
            grens = [0, *(np.flatnonzero(np.diff(vak)) + 1).tolist(), len(vak)]
            return [(int(vak[a]), slice(a, b)) for a, b in zip(grens, grens[1:])]

        for x, kolom in stroken(fx):
            for y, rij in stroken(fy):
                breed, hoog = kolom.stop - kolom.start, rij.stop - rij.start
                yield (
                    (x, y),
                    (rij, kolom),
                    np.broadcast_to(fx[kolom], (hoog, breed)),
                    np.broadcast_to(fy[rij, None], (hoog, breed)),
                )
        return
    fx, fy = _merc(lat, lon, z)
    tx, ty = np.floor(fx).astype(int), np.floor(fy).astype(int)
    for key in set(zip(tx.ravel().tolist(), ty.ravel().tolist())):
        m = (tx == key[0]) & (ty == key[1])
        yield key, m, fx[m], fy[m]


def _uitsnede(foto, px, py):
    """De beeldpunten van een foto op (px, py), vloeiend ertussenin. Een rechthoek gaat in één keer door OpenCV."""
    if px.ndim == 2 and max(px.shape) < 32767:
        return cv2.remap(
            foto, px.astype(np.float32), py.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE
        )
    from .glb import remap_points

    return remap_points(foto, px, py)


def tile_texture(ortho: Ortho, F, x0: float, z0: float, size: float = 500.0, px: int = 512):
    """Luchtfoto voor één wereldtegel; rij 0 = noordkant (kleinste z)."""
    g = (np.arange(px) + 0.5) / px * size
    X, Z = np.meshgrid(x0 + g, z0 + g)
    lat, lon = F.latlon(X, Z)
    return ortho.render(np.asarray(lat), np.asarray(lon), size / px)
