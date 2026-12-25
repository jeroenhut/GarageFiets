"""Hoogtemodel uit vrij beschikbare 'Terrarium'-hoogtetegels (AWS Open Data, geen sleutel nodig).

Hoogte = (R * 256 + G + B / 256) - 32768 meter. Zoom 14 geeft in Nederland ±6 m per pixel.
"""

from __future__ import annotations

import math
from pathlib import Path

import cv2
import httpx
import numpy as np

from .glb import remap_points

URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
Z = 14


def _xy(lat, lon, z=Z):
    n = 2**z
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    return (lon + 180) / 360 * n, (1 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2 * n


class DEM:
    def __init__(self, cache: Path | None = None, fetch=None, z: int = Z):
        self.z = z
        self.cache = cache
        self.tiles: dict[tuple[int, int], np.ndarray] = {}
        self.fetch = fetch or self._fetch
        self.client = None

    def _fetch(self, x: int, y: int) -> np.ndarray:
        p = self.cache / f"terrarium_{self.z}_{x}_{y}.png" if self.cache else None
        if p is not None and p.exists():
            data = p.read_bytes()
        else:
            self.client = self.client or httpx.Client(timeout=30)
            r = self.client.get(URL.format(z=self.z, x=x, y=y))
            r.raise_for_status()
            data = r.content
            if p is not None:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(data)
        img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR).astype(np.float32)
        b, g, r_ = img[..., 0], img[..., 1], img[..., 2]
        return r_ * 256 + g + b / 256 - 32768

    def _tile(self, x, y):
        if (x, y) not in self.tiles:
            try:
                self.tiles[(x, y)] = self.fetch(x, y)
            except Exception as e:  # geen hoogte: vlak (in Nederland vaak goed genoeg)
                print("Hoogtetegel mislukt:", x, y, e)
                self.tiles[(x, y)] = np.zeros((256, 256), np.float32)
        return self.tiles[(x, y)]

    def sample(self, lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
        lat, lon = np.asarray(lat, float), np.asarray(lon, float)
        fx, fy = _xy(lat, lon, self.z)
        out = np.zeros(lat.shape, np.float32)
        tx, ty = np.floor(fx).astype(int), np.floor(fy).astype(int)
        for key in set(zip(tx.ravel().tolist(), ty.ravel().tolist())):
            m = (tx == key[0]) & (ty == key[1])
            t = self._tile(*key)
            px = (fx[m] - key[0]) * 256 - 0.5
            py = (fy[m] - key[1]) * 256 - 0.5
            out[m] = remap_points(t, px, py)
        return out


class Geweigerd(RuntimeError):
    """De hoogtedienst antwoordt wel, maar heeft dit vak niet."""


class AHN:
    """Actueel Hoogtebestand Nederland (maaiveld, PDOK, CC-0): vakken van 1 km, elke 2,5 m een hoogte.

    De gewone hoogtetegels zijn te grof voor kleine Nederlandse heuvels als de VAM-berg."""

    URL = "https://service.pdok.nl/rws/actueel-hoogtebestand-nederland/wcs/v1_0"
    KADER = (50.7, 3.2, 53.7, 7.35)  # zuid, west, noord, oost
    VAKKEN = (10, 307, 280, 619)  # km in het Rijksdriehoekstelsel: west, zuid, oost, noord. Daarbuiten ligt er niets
    M, N = 1000, 400

    def __init__(self, cache: Path | None = None, fetch=None):
        self.cache, self.fetch = cache, fetch or self._fetch
        self.cellen: dict = {}
        self.client = None
        self.fouten = 0
        self.fout = ""  # laatste fout, voor het bouwverslag

    def _vragen(self, x, y):
        M, N = self.M, self.N
        basis = {"service": "WCS", "request": "GetCoverage"}
        twee = {
            **basis,
            "version": "2.0.1",
            "coverageid": "dtm_05m",
            "subset": [f"x({x},{x + M})", f"y({y},{y + M})"],
            "format": "image/tiff",
        }
        yield {**twee, "scalesize": f"x({N}),y({N})"}
        yield {**twee, "scalefactor": f"{N * 0.5 / M:g}"}
        for f in ("image/tiff", "GEOTIFF"):
            yield {
                **basis,
                "version": "1.0.0",
                "coverage": "dtm_05m",
                "bbox": f"{x},{y},{x + M},{y + M}",
                "crs": "EPSG:28992",
                "width": N,
                "height": N,
                "format": f,
            }
        yield twee  # op volle resolutie, en dan zelf verkleinen

    @staticmethod
    def _lees(d: bytes) -> np.ndarray:
        """GeoTIFF uit het geheugen. PDOK comprimeert met deflate en 'floating point predictor'; tifffile kan dat alleen met
        het losse pakket imagecodecs (daardoor kwam het AHN vóór 15.1 nooit binnen). GDAL, via rasterio, kan het altijd."""
        try:
            from rasterio.io import MemoryFile

            with MemoryFile(d) as m, m.open() as f:
                a = f.read(1).astype(np.float32)
                return a if f.nodata is None else np.where(a == np.float32(f.nodata), np.nan, a)
        except ImportError:
            import io

            import tifffile

            return np.squeeze(tifffile.imread(io.BytesIO(d))).astype(np.float32)

    def _fetch(self, x: int, y: int) -> np.ndarray:
        self.client = self.client or httpx.Client(timeout=60, follow_redirects=True)
        fout, nee = None, True
        for i, vraag in enumerate(self._vragen(x, y)):
            if getattr(self, "werkt", i) != i:  # wat eerder werkte, direct weer gebruiken
                continue
            try:
                r = self.client.get(self.URL, params=vraag)
            except httpx.HTTPError as e:
                fout, nee = str(e), False
                continue
            nee = nee and 400 <= r.status_code < 500 and r.status_code != 429
            d = r.content
            k = min((q for q in (d.find(b"II*\0"), d.find(b"MM\0*")) if q >= 0), default=-1)
            if r.status_code == 200 and k >= 0:
                try:
                    a = self._lees(d[k:])
                except Exception as e:  # deze vorm is niet te lezen: de volgende proberen
                    fout = f"{type(e).__name__}: {e}"
                    continue
                if a.ndim == 2:
                    if not hasattr(self, "werkt"):
                        print("AHN bereikt, aanvraagvorm", i + 1)
                    self.werkt = i
                    return (
                        a
                        if a.shape == (self.N, self.N)
                        else cv2.resize(a, (self.N, self.N), interpolation=cv2.INTER_NEAREST)
                    )
            fout = f"{r.status_code} {d[:160]!r}"
        raise (Geweigerd if nee and hasattr(self, "werkt") else RuntimeError)(fout)

    def cel(self, cx: int, cy: int):
        """Hoogtes van één vak, rij 0 = noord, nan = onbekend. None als er niets is."""
        k = (cx, cy)
        if k in self.cellen:
            return self.cellen[k]
        w, z, o, n = self.VAKKEN
        if not (w <= cx < o and z <= cy < n):  # over de grens: niet vragen, en vooral niet als storing tellen
            self.cellen[k] = None
            return None
        p = self.cache / f"ahn_{cx}_{cy}.npz" if self.cache else None
        a = None
        if p is not None and p.exists():
            try:
                a = np.load(p)["h"].astype(np.float32)
            except Exception:
                a = None
        if a is None and self.fouten < 3:
            for poging in range(2):
                try:
                    a = self.fetch(cx * self.M, cy * self.M)
                    self.fouten = 0
                    break
                except Geweigerd:
                    break
                except Exception as e:
                    if poging:
                        self.fouten += 1
                        self.fout = str(e)[:200]
                        print("AHN-vak mislukt:", cx, cy, str(e)[:200])
            if a is not None:
                a = np.where((a > -60) & (a < 400), a, np.nan)
                if p is not None:
                    p.parent.mkdir(parents=True, exist_ok=True)
                    np.savez_compressed(p, h=np.round(a, 2))
        self.cellen[k] = a if a is not None and np.isfinite(a).any() else None
        return self.cellen[k]


class Hoogtemodel(DEM):
    """Beste beschikbare hoogte: het AHN waar dat er is, anders de gewone hoogtetegels, met een zachte overgang."""

    def __init__(self, cache: Path | None = None, fetch=None, z: int = Z, ahn: AHN | None = None):
        super().__init__(cache, fetch, z)
        self.ahn = ahn or AHN(cache)
        self.heel: dict = {}
        self.fijn = False

    @property
    def bron(self):
        return "AHN (Nederland, 0,5 m)" if self.fijn else "Terrarium/SRTM"

    def weg(self, lat, lon):
        """Hoogte van een weg. Bij 0,5 m detail telt een sloot of muurtje naast de lijn mee: mediaan van vijf punten."""
        lat, lon = np.asarray(lat, float), np.asarray(lon, float)
        s = 1.2 / 111320
        k = s / np.cos(np.radians(lat))
        punten = [(0, 0), (s, 0), (-s, 0), (0, 1), (0, -1)]
        z = self.sample(np.concatenate([lat + a for a, _ in punten]), np.concatenate([lon + b * k for _, b in punten]))
        return np.median(z.reshape(5, -1), 0) if self.fijn else z[: len(lat)]

    def _vak(self, cx, cy):
        """Vak zonder gaten: kleine gaten (water, huizen) uit de buurt, grote uit de gewone hoogtetegels."""
        if (cx, cy) in self.heel:
            return self.heel[cx, cy]
        a = self.ahn.cel(cx, cy)
        if a is not None:
            from scipy.ndimage import distance_transform_edt

            self.fijn = True
            gat = ~np.isfinite(a)
            if gat.any():
                stap = AHN.M / AHN.N
                af, (iy, ix) = distance_transform_edt(gat, return_indices=True)
                vul = a[iy, ix]
                if af.max() * stap > 60:
                    from .gebouwdata import omreken

                    y, x = np.mgrid[0 : AHN.N, 0 : AHN.N]
                    lon, lat = omreken(
                        28992,
                        4326,
                        (cx * AHN.M + (x + 0.5) * stap).ravel(),
                        (cy * AHN.M + AHN.M - (y + 0.5) * stap).ravel(),
                    )
                    grof = super().sample(lat, lon).reshape(a.shape)
                    scheef = float(np.median((a - grof)[~gat]))
                    w = np.clip((af * stap - 60) / 80, 0, 1)
                    vul = vul * (1 - w) + (grof + scheef * np.exp(-af * stap / 300)) * w
                a = np.where(gat, vul, a).astype(np.float32)
        self.heel[cx, cy] = a
        return a

    def sample(self, lat, lon):
        lat, lon = np.asarray(lat, float), np.asarray(lon, float)
        z, w, n, o = AHN.KADER
        nl = (lat > z) & (lat < n) & (lon > w) & (lon < o)
        if not nl.any():
            return super().sample(lat, lon)
        from .gebouwdata import omreken

        x, y = np.full(lat.shape, np.inf), np.full(lat.shape, np.inf)
        x[nl], y[nl] = omreken(4326, 28992, lon[nl], lat[nl])
        uit = np.full(lat.shape, np.nan, np.float32)
        M, N = AHN.M, AHN.N
        cx, cy = np.full(lat.shape, -1), np.full(lat.shape, -1)
        cx[nl], cy[nl] = np.floor(x[nl] / M).astype(int), np.floor(y[nl] / M).astype(int)
        vakken = sorted(set(zip(cx[nl].tolist(), cy[nl].tolist())))
        w, z, o, n = AHN.VAKKEN
        nieuw = [k for k in vakken if k not in self.ahn.cellen and w <= k[0] < o and z <= k[1] < n]
        if len(nieuw) > 2:  # eerst één (welke aanvraagvorm werkt?), dan vier tegelijk
            from concurrent.futures import ThreadPoolExecutor

            self.ahn.cel(*nieuw[0])
            with ThreadPoolExecutor(4) as pool:
                list(pool.map(lambda k: self.ahn.cel(*k), nieuw[1:]))
        for k in vakken:
            a = self._vak(*k)
            if a is None:
                continue
            m = nl & (cx == k[0]) & (cy == k[1])
            uit[m] = remap_points(a, (x[m] / M - k[0]) * N - 0.5, (k[1] + 1 - y[m] / M) * N - 0.5)
        leeg = ~np.isfinite(uit)
        if leeg.any():
            uit[leeg] = super().sample(lat[leeg], lon[leeg])
        return uit
