"""ESA WorldCover 2021 (10 m, wereldwijd, CC BY 4.0): landgebruik waar OpenStreetMap niets heeft.

De kaart staat als Cloud-Optimized GeoTIFF op een openbare S3-bucket; we lezen alleen het stuk rond de route
(HTTP range requests via rasterio/GDAL), dus geen downloads van honderden MB.
Bron: ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021).
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np

URL = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{tile}_Map.tif"
# WorldCover-klasse -> onze landklasse (osm3d.LAND)
MAP = {
    10: "forest",
    20: "scrub",
    30: "meadow",
    40: "farmland",
    50: "residential",
    60: "rock",
    70: "snow",
    80: "water",
    90: "wetland",
    95: "wetland",
    100: "heath",
}


def tile_name(lat: float, lon: float) -> str:
    la, lo = int(math.floor(lat / 3) * 3), int(math.floor(lon / 3) * 3)
    return f"{'N' if la >= 0 else 'S'}{abs(la):02d}{'E' if lo >= 0 else 'W'}{abs(lo):03d}"


def sample(lat: np.ndarray, lon: np.ndarray, cache: Path | None = None) -> np.ndarray | None:
    """WorldCover-klasse (0 = onbekend) voor elk punt. None als het niet lukt (dan blijft alleen OSM)."""
    try:
        import rasterio
        from rasterio.windows import from_bounds
    except ImportError:
        return None
    lat = np.asarray(lat, float)
    lon = np.asarray(lon, float)
    out = np.zeros(lat.shape, np.uint8)
    names = {tile_name(a, b) for a, b in zip(lat.ravel()[::97], lon.ravel()[::97])}
    names |= {
        tile_name(float(lat.min()), float(lon.min())),
        tile_name(float(lat.max()), float(lon.max())),
        tile_name(float(lat.min()), float(lon.max())),
        tile_name(float(lat.max()), float(lon.min())),
    }
    ok = False
    env = dict(
        GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
        CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
        GDAL_HTTP_MULTIRANGE="YES",
        GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES",
        GDAL_HTTP_TIMEOUT="60",
    )
    try:  # Windows: GDAL vindt de certificaten anders soms niet
        import certifi

        env["CURL_CA_BUNDLE"] = certifi.where()
    except ImportError:
        pass
    if cache is not None:
        cache.mkdir(parents=True, exist_ok=True)
    for name in sorted(names):
        la0 = (1 if name[0] == "N" else -1) * int(name[1:3])
        lo0 = (1 if name[3] == "E" else -1) * int(name[4:7])
        sel = (lat >= la0) & (lat < la0 + 3) & (lon >= lo0) & (lon < lo0 + 3)
        if not sel.any():
            continue
        w, s, e, n = (
            float(lon[sel].min()) - 0.002,
            float(lat[sel].min()) - 0.002,
            float(lon[sel].max()) + 0.002,
            float(lat[sel].max()) + 0.002,
        )
        key = cache / f"wc_{name}_{w:.4f}_{s:.4f}_{e:.4f}_{n:.4f}.npz" if cache is not None else None
        try:
            if key is not None and key.exists():
                z = np.load(key)
                arr, tr = z["arr"], tuple(z["tr"])
            else:
                with rasterio.Env(**env), rasterio.open(_src(URL.format(tile=name))) as src:
                    win = from_bounds(w, s, e, n, src.transform).round_offsets().round_lengths()
                    arr = src.read(1, window=win)
                    t = src.window_transform(win)
                    tr = (t.c, t.a, t.f, t.e)
                if key is not None:
                    np.savez_compressed(key, arr=arr, tr=np.array(tr))
            c0, dx, r0, dy = tr
            col = np.clip(((lon[sel] - c0) / dx).astype(int), 0, arr.shape[1] - 1)
            row = np.clip(((lat[sel] - r0) / dy).astype(int), 0, arr.shape[0] - 1)
            out[sel] = arr[row, col]
            ok = True
        except Exception as e:
            print("WorldCover niet bereikbaar voor", name, "-", str(e).split("\n")[0][:80])
    return out if ok else None


def _src(u: str) -> str:
    return "/vsicurl/" + u if u.startswith("http") else u
