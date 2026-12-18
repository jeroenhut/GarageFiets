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
