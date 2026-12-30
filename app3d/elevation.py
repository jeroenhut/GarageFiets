"""Mooie, betrouwbare hoogteprofielen, ook in het buitenland.

Bronnen, beste eerst:
1. Eigen hoogtebestanden (GeoTIFF) in bibliotheek/dem: bijvoorbeeld een 1-5 m laserhoogtemodel van
   het land waar je gaat fietsen (Frankrijk RGE ALTI, Spanje MDT05, Zwitserland swissALTI3D,
   Oostenrijk DGM, Italië regionaal). Eén keer downloaden, daarna snel en precies.
2. Frankrijk: de gratis hoogte-API van IGN (RGE ALTI 1 m, geen sleutel).
3. Nederland het AHN, de rest van Europa laserhoogtes (Mapterhorn), en als laatste redmiddel de grove wereldkaart (dem.py).

Daarna: bruggen en tunnels uit OpenStreetMap recht trekken (een hoogtemodel ziet het dal onder
de brug of de berg boven de tunnel), uitschieters eruit en glad strijken over ±40 m, net als de
hoogtemeters in ROUVY of Strava.
"""

from __future__ import annotations

import math
from pathlib import Path

import httpx
import numpy as np

from app.route import Route, haversine

VERSION = 5  # 5: laserhoogtes in heel Europa (dem.Laser); 4: langs de grens valt het AHN niet meer weg; 3: AHN komt nu echt binnen, en minder gladstrijken bij een precieze bron; bij opnieuw bouwen wordt het profiel van een route vernieuwd
STEP = 10.0
MAX_GRADE = 0.22  # steiler dan 22% over 10 m is op een verharde weg vrijwel altijd een fout in het model


# ------------------------------------------------------------------ bronnen


class LocalDTM:
    """GeoTIFF-hoogtebestanden in een map. Met rasterio (elke projectie) of zonder (alleen lat/lon-rasters)."""

    def __init__(self, folder: Path):
        self.files = []
        if not folder or not folder.exists():
            return
        for p in sorted(list(folder.glob("**/*.tif")) + list(folder.glob("**/*.tiff"))):
            try:
                self.files.append(self._open(p))
            except Exception as e:
                print("Hoogtebestand overgeslagen:", p.name, e)

    def _open(self, p: Path):
        """Opent een GeoTIFF. Liefst met rasterio; zonder dat pakket met tifffile, en dan alleen voor eenvoudige
        bestanden."""
        try:
            import rasterio
            from rasterio.warp import transform_bounds

            ds = rasterio.open(p)
            b = transform_bounds(ds.crs, "EPSG:4326", *ds.bounds) if ds.crs else ds.bounds
            return {"kind": "rio", "ds": ds, "bbox": b, "name": p.name}
        except ImportError:
            import tifffile

            t = tifffile.TiffFile(p)
            pg = t.pages[0]
            tie = pg.tags["ModelTiepointTag"].value
            sc = pg.tags["ModelPixelScaleTag"].value
            arr = pg.asarray().astype(np.float32)
            x0, y0, dx, dy = tie[3], tie[4], sc[0], sc[1]
            if not (-180 <= x0 <= 180 and -90 <= y0 <= 90):
                raise ValueError("geen lat/lon-raster: installeer rasterio voor geprojecteerde bestanden")
            h, w = arr.shape[:2]
            return {
                "kind": "tif",
                "arr": arr,
                "x0": x0,
                "y0": y0,
                "dx": dx,
                "dy": dy,
                "bbox": (x0, y0 - h * dy, x0 + w * dx, y0),
                "name": p.name,
            }

    def sample(self, lat, lon):
        """Hoogte uit de eigen bestanden. Het eerste bestand dat een punt kent, geldt; NaN als geen enkel bestand het
        kent."""
        out = np.full(len(lat), np.nan)
        for f in self.files:
            w, s, e, n = f["bbox"]
            m = np.isnan(out) & (lon >= w) & (lon <= e) & (lat >= s) & (lat <= n)
            if not m.any():
                continue
            if f["kind"] == "rio":
                from rasterio.warp import transform

                ds = f["ds"]
                xs, ys = (
                    transform("EPSG:4326", ds.crs, lon[m].tolist(), lat[m].tolist()) if ds.crs else (lon[m], lat[m])
                )
                vals = np.array([v[0] for v in ds.sample(zip(xs, ys))], float)
                if ds.nodata is not None:
                    vals[vals == ds.nodata] = np.nan
            else:
                c = (lon[m] - f["x0"]) / f["dx"] - 0.5
                r = (f["y0"] - lat[m]) / f["dy"] - 0.5
                a = f["arr"]
                c0 = np.clip(np.floor(c).astype(int), 0, a.shape[1] - 2)
                r0 = np.clip(np.floor(r).astype(int), 0, a.shape[0] - 2)
                fc, fr = np.clip(c - c0, 0, 1), np.clip(r - r0, 0, 1)
                vals = (
                    a[r0, c0] * (1 - fc) * (1 - fr)
                    + a[r0, c0 + 1] * fc * (1 - fr)
                    + a[r0 + 1, c0] * (1 - fc) * fr
                    + a[r0 + 1, c0 + 1] * fc * fr
                )
                vals[vals < -1000] = np.nan
            out[np.where(m)[0]] = vals
        return out


def in_france(lat, lon) -> np.ndarray:
    return (lat > 41.3) & (lat < 51.1) & (lon > -5.2) & (lon < 9.6)


def _raakt_frankrijk(lat, lon) -> bool:
    """in_france is een ruim kader met half België erin. Vraag dat dan niet aan de Franse dienst: die weigert na een tijdje."""
    from .europa import land

    i = np.linspace(0, len(lat) - 1, 9).astype(int)
    return any(land(float(lat[k]), float(lon[k])) in ("FRA", None) for k in i)


def ign_france(lat, lon, client: httpx.Client | None = None) -> np.ndarray:
    """IGN Géoplateforme, RGE ALTI (1-5 m). Gratis, geen sleutel."""
    c = client or httpx.Client(timeout=40)
    out = np.full(len(lat), np.nan)
    for i in range(0, len(lat), 150):
        la, lo = lat[i : i + 150], lon[i : i + 150]
        r = c.get(
            "https://data.geopf.fr/altimetrie/1.0/calcul/alti/rest/elevation.json",
            params={
                "lon": "|".join(f"{x:.6f}" for x in lo),
                "lat": "|".join(f"{x:.6f}" for x in la),
                "resource": "ign_rge_alti_wld",
                "zonly": "true",
            },
        )
        r.raise_for_status()
        z = np.array(r.json()["elevations"], float)
        z[z < -1000] = np.nan
        out[i : i + len(z)] = z
    return out


# ------------------------------------------------------------------ bruggen en tunnels


def structures(route: Route, elements: list[dict], d: np.ndarray, lat, lon) -> list[tuple[float, float, str]]:
    """Stukken van de route die over een brug of door een tunnel uit OSM lopen: [(d0, d1, soort)]."""
    from scipy.spatial import cKDTree

    from app.route import to_local_xy

    lat0, lon0 = float(route.lat[0]), float(route.lon[0])
    rx, ry = to_local_xy(lat, lon, lat0, lon0)
    flags = np.zeros(len(d), int)  # 1 brug, 2 tunnel
    for el in elements:
        t = el.get("tags") or {}
        kind = 1 if t.get("bridge") not in (None, "no") else 2 if t.get("tunnel") not in (None, "no") else 0
        if not kind or "highway" not in t or "geometry" not in el:
            continue
        g = el["geometry"]
        gx, gy = to_local_xy(np.array([p["lat"] for p in g]), np.array([p["lon"] for p in g]), lat0, lon0)
        # dicht bemonsteren en kijken welke routepunten erop liggen
        pts = []
        for k in range(len(gx) - 1):
            n = max(2, int(math.hypot(gx[k + 1] - gx[k], gy[k + 1] - gy[k]) / 2))
            pts += list(zip(np.linspace(gx[k], gx[k + 1], n), np.linspace(gy[k], gy[k + 1], n)))
        if not pts:
            continue
        dist, _ = cKDTree(pts).query(np.c_[rx, ry], distance_upper_bound=6)
        flags[np.isfinite(dist)] = kind
    out, i = [], 0
    while i < len(flags):
        if flags[i]:
            j = i
            while j + 1 < len(flags) and flags[j + 1] == flags[i]:
                j += 1
            if d[j] - d[i] >= 15:
                out.append(
                    (float(d[max(i - 1, 0)]), float(d[min(j + 1, len(d) - 1)]), "brug" if flags[i] == 1 else "tunnel")
                )
            i = j + 1
        else:
            i += 1
    return out


# ------------------------------------------------------------------ verfijnen


def _smooth(z, sigma_pts):
    """Maakt een rij waarden glad met een Gauss-venster van `sigma_pts` punten. De randen blijven op hun plek."""
    k = int(3 * sigma_pts)
    if k < 1:
        return z
    w = np.exp(-0.5 * (np.arange(-k, k + 1) / sigma_pts) ** 2)
    w /= w.sum()
    zp = np.pad(z, k, mode="edge")
    return np.convolve(zp, w, mode="valid")


def refine(
    route: Route, *, dem=None, local: LocalDTM | None = None, elements=None, use_ign=True, client=None, log=print
) -> tuple[Route, dict]:
    """Nieuwe route met verbeterd hoogteprofiel + verslag {bron, bruggen, tunnels, klim_voor, klim_na}."""
    d = np.arange(0, route.length + 1e-6, STEP)
    if d[-1] < route.length:
        d = np.append(d, route.length)
    lat, lon = np.interp(d, route.dist, route.lat), np.interp(d, route.dist, route.lon)
    z = np.full(len(d), np.nan)
    src = []
    if local and local.files:
        z = local.sample(lat, lon)
        if np.isfinite(z).any():
            src.append(f"eigen hoogtebestand ({int(np.isfinite(z).mean() * 100)}%)")
    fr = np.isnan(z) & in_france(lat, lon)
    if use_ign and fr.sum() > len(d) * 0.2 and _raakt_frankrijk(lat, lon):
        try:
            z[fr] = ign_france(lat[fr], lon[fr], client)
            src.append("IGN RGE ALTI (Frankrijk, 1 m)")
        except Exception as e:
            log("IGN-hoogte niet bereikbaar, val terug:", e)
    if np.isnan(z).any() and dem is not None:
        m = np.isnan(z)
        z[m] = getattr(dem, "weg", dem.sample)(lat[m], lon[m])
        src.append(getattr(dem, "bron", "Terrarium/SRTM"))
    if np.isnan(z).all():  # niets: houd wat de route al had
        z = np.interp(d, route.dist, route.ele)
        src = ["route (GPX/BRouter)"]
    z = np.interp(d, d[np.isfinite(z)], z[np.isfinite(z)])

    # bruggen en tunnels: rechte lijn tussen de opritten
    st = structures(route, elements or [], d, lat, lon)
    for d0, d1, _ in st:
        i0, i1 = np.searchsorted(d, d0), np.searchsorted(d, d1)
        if i1 > i0:
            z[i0 : i1 + 1] = np.linspace(z[i0], z[i1], i1 - i0 + 1)

    # uitschieters (pieken van één punt) eruit, dan glad strijken: ±40 m, bij het AHN ±20 m (anders verdwijnt een korte muur)
    med = np.array([np.median(z[max(0, i - 2) : i + 3]) for i in range(len(z))])
    z = np.where(np.abs(z - med) > 4, med, z)
    z = _smooth(z, 1.0 if getattr(dem, "fijn", False) else 2.0)
    # onmogelijke hellingen begrenzen (vooruit en achteruit)
    for _ in range(3):
        dz = np.clip(np.diff(z), -MAX_GRADE * STEP, MAX_GRADE * STEP)
        z = (
            np.concatenate([[z[0]], z[0] + np.cumsum(dz)]) * 0.5
            + np.concatenate([z[-1] - np.cumsum(dz[::-1])[::-1], [z[-1]]]) * 0.5
        )

    def climb(e):
        return float(np.sum(np.clip(np.diff(e), 0, None)))

    new = Route(route.name, lat, lon, z)
    rep = {
        "bron": " + ".join(src),
        "bruggen": sum(1 for s in st if s[2] == "brug"),
        "tunnels": sum(1 for s in st if s[2] == "tunnel"),
        "klim_voor": round(climb(route.ele)),
        "klim_na": round(climb(new.ele)),
        "max_helling": round(float(np.max(np.abs(new.grade))) * 100, 1),
    }
    return new, rep


__all__ = ["refine", "LocalDTM", "ign_france", "structures", "haversine"]
