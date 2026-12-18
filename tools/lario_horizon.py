"""Maak een lokale, optionele achtergrond voor Domaso. Bestaande ritgegevens blijven intact."""
import argparse
import json
import tempfile
from pathlib import Path

import cv2
import httpx
import numpy as np
from scipy.spatial import cKDTree

from app import config
from app3d.glb import write_glb
from app3d.ortho import _merc
from app3d.world import Frame

EOX = "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2020_3857/default/g/13/{y}/{x}.jpg"
DEM = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/11/{x}/{y}.png"
OUT = config.DATA / "lario-horizon-v1"


def mosaic(cache, client, source, xs, ys):
    def tile(x, y):
        path = cache / ("eox" if source == EOX else "dem") / f"{x}_{y}.{source[-3:]}"
        if path.is_file():
            img = cv2.imread(str(path))
            if img is not None and img.shape == (256, 256, 3):
                return img
        if client is None:
            raise ValueError(f"Tegel ontbreekt in cache: {path}")
        print(f"Download {path.name}", flush=True)
        res = client.get(source.format(x=x, y=y))
        res.raise_for_status()
        img = cv2.imdecode(np.frombuffer(res.content, np.uint8), cv2.IMREAD_COLOR)
        if img is None or img.shape != (256, 256, 3):
            raise ValueError(f"Geen geldige tegel voor {path}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(res.content)
        return img

    return np.vstack([np.hstack([tile(x, y) for x in xs]) for y in ys])


def project(frame, grid, x, z, zoom, left, top):
    u, v = _merc(*frame.latlon(x, z), zoom)
    px, py = (u - left) * 256 - 0.5, (v - top) * 256 - 0.5
    if px.min() < 0 or py.min() < 0 or px.max() >= grid.shape[1] - 1 or py.max() >= grid.shape[0] - 1:
        raise ValueError("Raster valt buiten de bron")
    return cv2.remap(grid, px.astype("f"), py.astype("f"), cv2.INTER_LINEAR)


def build(w, cache, out, client=None):
    origin = w["origin"]
    if abs(origin["lat"] - 46.15064) > 1e-5 or abs(origin["lon"] - 9.331) > 1e-5:
        raise ValueError("Deze achtergrond hoort bij de meegeleverde Domaso-route.")
    frame = Frame(origin["lat"], origin["lon"])
    pixels = mosaic(cache, client, EOX, range(4304, 4312), range(2906, 2913))
    # Zelfde wereldrechthoek in horizon.js. Noord boven, alle negen delen delen een beeld.
    x, z = np.meshgrid(-12700 + (np.arange(1792) + 0.5) * 21800 / 1792,
                       -11200 + (np.arange(1664) + 0.5) * 20700 / 1664)
    im = project(frame, pixels, x, z, 13, 4304, 2906).astype("f")
    im += (im - cv2.GaussianBlur(im, (0, 0), 2.2)) * 0.48
    im = np.clip(im * [1.23, 1.30, 1.38] + [18, 12, 12], 0, 255).astype("uint8")
    if not cv2.imwrite(str(out / "lario.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 90]):
        raise IOError("Schrijven luchtbeeld mislukt")

    # Doorlopend reliëf buiten de bestaande 9 km. Onder de rand door laten lopen.
    b, g, r = cv2.split(mosaic(cache, client, DEM, range(1075, 1079), range(725, 730)).astype("f"))
    heights = r * 256 + g + b / 256 - 32768
    step = 180
    axis = np.arange(-21600, 21601, step)
    x, z = np.meshgrid(axis, axis)
    h = project(frame, heights, x, z, 11, 1075, 725) - origin["ele"]
    route = w["route"]
    d = cKDTree(np.c_[route["x"], route["z"]]).query(np.stack([x, z], -1))[0]
    dz, dx = np.gradient(h, step)
    n = np.stack([-dx, np.ones_like(h), -dz], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    mix = np.clip((h - 950) / 1300, 0, 1)[..., None]
    col = (1 - mix) * [0.062, 0.104, 0.096] + mix * [0.24, 0.245, 0.26]
    h -= np.clip((9300 - d) / 1000, 0, 1) * 330
    ids = np.arange(x.size).reshape(x.shape)
    face = np.stack([ids[:-1, :-1], ids[1:, :-1], ids[:-1, 1:],
                     ids[:-1, 1:], ids[1:, :-1], ids[1:, 1:]], -1)
    face = face[d[:-1, :-1] > 8200]
    keep, indices = np.unique(face, return_inverse=True)
    write_glb(out / "ridges.glb", [dict(name="Ridges", pos=np.c_[x.ravel(), h.ravel(), z.ravel()][keep],
              nrm=n.reshape(-1, 3)[keep], col=col.reshape(-1, 3)[keep], idx=indices.ravel())])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Haal ontbrekende bronbeelden op voor privégebruik")
    args = parser.parse_args()
    w = json.loads((config.ROOT / "domaso/world/world.json").read_bytes())
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as tmp, httpx.Client(timeout=30, follow_redirects=True) as client:
        build(w, OUT / "cache", Path(tmp), client if args.download else None)
        for name in ("ridges.glb", "lario.jpg"):
            (Path(tmp) / name).replace(OUT / name)
    print("Berglaag gereed. Open Domaso opnieuw.")


if __name__ == "__main__":
    main()

