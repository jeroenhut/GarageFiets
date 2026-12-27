"""Wat er op het verre land staat (15.9): bossen, hagen, losse bomen, dorpen en een kerk, tot ruim 5 km van de route.

Tot en met 15.8 was het land buiten de strook van 300 m leeg. De speler tekent alles hieruit als platte bomen en
eenvoudige huizen (web3d/verteland.js); dichtbij neemt de gewone wereld het over.
Waar iets staat komt uit ESA WorldCover (landcover.py, vakjes van 10 m). Welke boom of welk huis het precies is, is verzonnen.
Binnen de strook staan de echte huizen en bomen ook in het bestand: die zie je zolang hun tegel nog niet geladen is.

verte.pts: getallen van 4 bytes, acht per ding: soort, x, y, z, a, b, c, d
  0 loofboom, 1 naaldboom: a = maat, b = extra breedte       2 huis: a = breed, b = lang, c = hoogte van de muur, d = draaiing
  3 kerk: a = maat, d = draaiing                             + 10: hoort bij een tegel (weg zodra die geladen is)
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

VER = 5200.0
UITLOPEN = 2800.0  # vanaf hier wordt het steeds dunner; tot en met 15.15 hield het bos op een berg ineens op
BANDEN = (
    (300.0, 800.0, 13.0, 1.0),
    (800.0, 1900.0, 22.0, 1.45),
    (1900.0, VER, 42.0, 2.3),
)  # van, tot, afstand, breedte
HEG = dict(brits=0.62, atlantisch=0.62, noordzee=0.42, midden=0.32, frans=0.3, laagland=0.3, alpen=0.2, iberisch=0.14)
MAX = 90_000


def perceel(x, z):
    """Plek in een licht gebogen raster van percelen. Dezelfde formule staat in web3d/gpu.js (velden), zodat hagen op de grens
    van twee kleuren gras staan."""
    a = 0.9 * np.sin(x / 1900.0) + 0.7 * np.cos(z / 2300.0)
    c, s = np.cos(a), np.sin(a)
    return (x * c + z * s) / 175.0, (z * c - x * s) / 240.0


def _raster(x0, x1, z0, z1, stap, rng):
    X, Z = np.meshgrid(np.arange(x0, x1, stap), np.arange(z0, z1, stap))
    X, Z = X.ravel(), Z.ravel()
    return X + rng.uniform(-0.42, 0.42, len(X)) * stap, Z + rng.uniform(-0.42, 0.42, len(Z)) * stap


class Landgebruik:
    """WorldCover rond de route, in vakjes van 20 m."""

    STAP = 20.0

    def __init__(self, F, rx, rz, cache):
        from . import landcover

        m = VER + 300
        self.x0, self.z0 = float(rx.min() - m), float(rz.min() - m)
        X, Z = np.meshgrid(np.arange(self.x0, rx.max() + m, self.STAP), np.arange(self.z0, rz.max() + m, self.STAP))
        la, lo = F.latlon(X, Z)
        self.k = landcover.sample(np.asarray(la), np.asarray(lo), cache=cache)

    def __bool__(self):
        return self.k is not None and bool(self.k.any())

    def op(self, x, z):
        """Klasse op punten; 0 = onbekend of buiten beeld."""
        c = np.floor((np.asarray(x) - self.x0) / self.STAP + 0.5).astype(int)
        r = np.floor((np.asarray(z) - self.z0) / self.STAP + 0.5).astype(int)
        ok = (r >= 0) & (c >= 0) & (r < self.k.shape[0]) & (c < self.k.shape[1])
        uit = np.zeros(np.shape(c), np.uint8)
        uit[ok] = self.k[r[ok], c[ok]]
        return uit


def buiten(land, hoogte, rx, rz, zone, naald, rng):
    """Alles buiten de strook langs de route. hoogte(x, z) = het oppervlak van far.glb; naald(y) = aandeel naaldbomen."""
    lijn, uit = cKDTree(np.stack([rx, rz], 1)), []
    for van, tot, stap, breed in BANDEN:
        for x0 in np.arange(rx.min() - tot, rx.max() + tot, 2000.0):  # in repen, anders wordt het raster te groot
            x, z = _raster(x0, x0 + 2000.0, rz.min() - tot, rz.max() + tot, stap, rng)
            d = lijn.query(np.stack([x, z], 1), distance_upper_bound=tot)[0]
            ok = (d >= van) & (d < tot)
            if tot > UITLOPEN:
                f = np.clip((d - UITLOPEN) / (VER - UITLOPEN), 0, 1)
                ok &= rng.random(len(d)) > f * f * (3 - 2 * f)
            x, z = x[ok], z[ok]
            if not len(x):
                continue
            k = land.op(x, z)
            kans = rng.random(len(x))
            u, v = perceel(x, z)
            # op een perceelsgrens: per stuk grens wel of geen haag
            pu, pv = np.round(u), np.round(v)
            bij_u, bij_v = np.abs(u - pu) * 175 < stap * 0.5, np.abs(v - pv) * 240 < stap * 0.5
            zaad = np.where(bij_u, pu * 12.9898 + np.floor(v) * 78.233, pv * 37.719 + np.floor(u) * 11.135 + 5)
            heg = (bij_u | bij_v) & (np.abs(np.sin(zaad) * 43758.5453) % 1 < HEG.get(zone, 0.26))
            open_ = np.isin(k, (30, 40, 90, 100))
            boom = (k == 10) | (open_ & heg & (kans < 0.7)) | ((k == 20) & (kans < 0.45)) | (open_ & (kans > 0.996))
            y = hoogte(x, z)
            if boom.any():
                i = np.flatnonzero(boom & np.isfinite(y))
                bos = k[i] == 10
                nd = (rng.random(len(i)) < naald(y[i])) & bos
                maat = np.where(bos, rng.uniform(0.8, 1.2, len(i)), rng.uniform(0.35, 0.8, len(i)))
                # in het bos ligt het oppervlak zelf al op boomhoogte (far.py): dan steken alleen de kruinen eruit
                zak = np.where(bos & (d[ok][i] > 440), 9.0, 0.6)
                uit.append(
                    np.stack([nd * 1.0, x[i], y[i] - zak, z[i], maat, np.full(len(i), breed), 0 * maat, 0 * maat], 1)
                )
            huis = (k == 50) & (kans < 0.62) & np.isfinite(y)
            if huis.any():
                # alleen elke zoveel meter een huis: het raster van de bomen is dichter
                i = np.flatnonzero(huis)
                cel = max(27.0, stap)
                _, eerste = np.unique(np.stack([x[i] // cel, z[i] // cel], 1), axis=0, return_index=True)
                i = i[eerste]
                n = len(i)
                hoek = (
                    np.sin(np.floor(x[i] / 210) * 12.9 + np.floor(z[i] / 170) * 78.2) * 3.0
                    + rng.integers(0, 2, n) * np.pi / 2
                )
                f = 1.0 if breed < 2 else 1.35
                uit.append(
                    np.stack(
                        [
                            np.full(n, 2.0),
                            x[i],
                            y[i] - 0.8,
                            z[i],
                            rng.uniform(7, 10, n) * f,
                            rng.uniform(9, 17, n) * f,
                            rng.uniform(3.6, 7, n),
                            hoek,
                        ],
                        1,
                    )
                )
                cel, tel = np.unique(np.stack([x[i] // 900, z[i] // 900], 1), axis=0, return_counts=True)
                for (cx, cz), t in zip(cel, tel):
                    if t < 45:
                        continue
                    j = i[(x[i] // 900 == cx) & (z[i] // 900 == cz)]
                    m = j[np.argmin((x[j] - x[j].mean()) ** 2 + (z[j] - z[j].mean()) ** 2)]
                    uit.append(np.array([[3.0, x[m], y[m] - 0.5, z[m], rng.uniform(0.9, 1.25), 0, 0, 0.1]]))
    return np.concatenate(uit) if uit else np.zeros((0, 8))


def binnen(bomen, huizen):
    """Echte huizen en een deel van de echte bomen van de tegels, voor zolang die niet geladen zijn.
    bomen: (x, y, z, maat, naald); huizen: (x, y, z, breed, lang, muur, draaiing)."""
    uit = []
    if len(bomen):
        b = np.asarray(bomen, float)[::3]
        n = np.zeros(len(b))
        uit.append(np.stack([10 + b[:, 4], b[:, 0], b[:, 1], b[:, 2], b[:, 3], n + 1.6, n, n], 1))
    if len(huizen):
        h = np.asarray(huizen, float)
        uit.append(np.stack([np.full(len(h), 12.0), h[:, 0], h[:, 1], h[:, 2], h[:, 3], h[:, 4], h[:, 5], h[:, 6]], 1))
    return np.concatenate(uit) if uit else np.zeros((0, 8))


def schrijf(pad: Path, *delen) -> int:
    """Schrijft de plekken van het verre land als rij kleine getallen (`verte.pts`). -> aantal"""
    alles = np.concatenate([d for d in delen if len(d)] or [np.zeros((0, 8))])
    if len(alles) > MAX:
        # Heel lange route: gelijkmatig uitdunnen, maar kerken en huizen gaan voor. Daaraan herken je een dorp; een bos met
        # minder bomen blijft een bos. Tot 15.9 konden ook kerken wegvallen.
        soort = alles[:, 0] % 10
        rang = np.where(soort == 3, 0, np.where(soort == 2, 1, 2)) + np.random.default_rng(5).random(len(alles))
        alles = alles[np.sort(np.argsort(rang, kind="stable")[:MAX])]
    pad.write_bytes(alles.astype("<f4").tobytes())
    return len(alles)
