"""Het zichtbare wegdek van de route (15.17): waar liggen kasseien, klinkers, betonplaten of grind volgens OpenStreetMap?

Tot en met 15.16 was de weg van de route altijd asfalt, ook op de Paterberg, en lagen er in sommige streken op willekeurige
plekken betonplaten. Je voelde de kasseien wel (app/terrain.py), maar je zag ze niet.

De uitkomst staat in dek.json naast world.json. De bouwer maakt hem meteen; voor een wereld van een oudere versie maakt de
server hem de eerste keer dat je hem opent. Opnieuw bouwen hoeft dus niet.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from app.route import R_EARTH

from . import osm3d

VERSIE = 1
ASFALT, BETON, KASSEI, KLINKER, GRIND = SOORTEN = ("asfalt", "beton", "kassei", "klinker", "grind")
KORTSTE = 12.0  # een stuk korter dan dit is een oversteek of een slordigheid in de kaart
TRAAG = ("footway", "path", "cycleway", "steps", "pedestrian", "bridleway", "corridor")


def soort(tags: dict) -> str:
    """Wegdek volgens de kaart. Zonder gegevens is het asfalt, behalve op een veldweg."""
    s, hw = tags.get("surface", ""), tags.get("highway", "")
    if s.startswith("concrete"):
        return BETON
    if s in osm3d.SETTS:
        return KASSEI if s in osm3d.KASSEIEN else KLINKER
    if s in osm3d.UNPAVED or (not s and hw in ("track", "bridleway") and tags.get("tracktype") != "grade1"):
        return GRIND
    return ASFALT


def langs(x, z, stap: float, herkomst: dict, elementen: list) -> list:
    """Stukken van de lijn die geen asfalt zijn: [[van, tot, soort], ...] in meters langs de lijn.

    Elk punt krijgt het wegdek van de dichtstbijzijnde weg die dezelfde kant op loopt, zodat een zijstraat van klinkers de
    doorgaande weg niet meeneemt. Een fietspad of stoep naast de weg telt pas als er geen rijbaan is."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    if len(x) < 3:
        return []
    k = math.radians(1) * R_EARTH
    kx = k * math.cos(math.radians(herkomst["lat"]))
    doos = (x.min() - 20, x.max() + 20, z.min() - 20, z.max() + 20)
    punten, richting, code, straf = [], [], [], []
    for el in elementen:
        t = el.get("tags") or {}
        if el.get("type") != "way" or "highway" not in t or len(el.get("geometry") or ()) < 2:
            continue
        P = np.array(
            [((p["lon"] - herkomst["lon"]) * kx, (herkomst["lat"] - p["lat"]) * k) for p in el["geometry"] if p]
        )
        if len(P) < 2 or P[:, 0].max() < doos[0] or P[:, 0].min() > doos[1]:
            continue
        if P[:, 1].max() < doos[2] or P[:, 1].min() > doos[3]:
            continue
        c, s = SOORTEN.index(soort(t)), 3.0 if t["highway"] in TRAAG else 0.0
        for a, b in zip(P[:-1], P[1:]):
            L = float(np.hypot(*(b - a)))
            if L < 0.05:
                continue
            q = (np.arange(max(1, math.ceil(L / 3.0))) + 0.5) / max(1, math.ceil(L / 3.0))
            punten.append(a + (b - a) * q[:, None])
            richting.append(np.repeat([(b - a) / L], len(q), 0))
            code.append(np.full(len(q), c))
            straf.append(np.full(len(q), s))
    if not punten:
        return []
    Q, D, C, S = (np.concatenate(v) for v in (punten, richting, code, straf))
    if not C.any():
        return []
    lijn = np.stack([x, z], 1)
    gaat = np.gradient(lijn, axis=0)
    gaat /= np.maximum(1e-6, np.hypot(gaat[:, 0], gaat[:, 1]))[:, None]
    ver, wie = cKDTree(Q).query(lijn, k=min(8, len(Q)), distance_upper_bound=12.0)
    ver, wie = ver.reshape(len(x), -1), wie.reshape(len(x), -1)
    niets = wie >= len(Q)
    wie = np.where(niets, 0, wie)
    dwars = np.abs((D[wie] * gaat[:, None, :]).sum(2)) < 0.8
    kost = np.where(niets | dwars, np.inf, ver + S[wie])
    beste = kost.argmin(1)
    rij = np.arange(len(x))
    dek = np.where(np.isfinite(kost[rij, beste]), C[wie[rij, beste]], 0)
    return _stukken(dek, stap)


def _stukken(dek: np.ndarray, stap: float) -> list:
    """Maakt van een code per punt een lijst met stukken. Korte onderbrekingen gaan op in het stuk ervoor."""
    grens = np.r_[0, np.flatnonzero(np.diff(dek)) + 1, len(dek)]
    lijst: list = []
    for a, b in zip(grens[:-1], grens[1:]):
        c = int(dek[a])
        if lijst and ((b - a) * stap < KORTSTE or c == lijst[-1][2]):
            lijst[-1][1] = int(b)
        else:
            lijst.append([int(a), int(b), c])
    samen: list = []
    for a, b, c in lijst:
        if samen and samen[-1][2] == c:
            samen[-1][1] = b
        else:
            samen.append([a, b, c])
    return [[round(a * stap, 1), round(b * stap, 1), SOORTEN[c]] for a, b, c in samen if c]


def van_wereld(wereld_map: Path, osm_pad: Path, vers: bool = False) -> dict:
    """Het wegdek van een gebouwde wereld, uit dek.json of anders berekend uit de kaartgegevens van de bouw.

    Zonder kaartgegevens zijn er geen stukken en blijft alles asfalt; dat wordt niet bewaard, want de gegevens kunnen op een
    netwerkschijf even onbereikbaar zijn. vers=True rekent altijd opnieuw."""
    pad, w = wereld_map / "dek.json", wereld_map / "world.json"
    if not vers:
        try:
            oud = json.loads(pad.read_text("utf-8"))
            if oud.get("versie") == VERSIE and pad.stat().st_mtime >= w.stat().st_mtime:
                return oud
        except (OSError, ValueError):
            pass
    W = json.loads(w.read_text("utf-8"))
    try:
        elementen = json.loads(osm_pad.read_text("utf-8")).get("elements") or []
    except (OSError, ValueError):
        return {"versie": VERSIE, "stukken": []}
    R = W["route"]
    uit = {"versie": VERSIE, "stukken": langs(R["x"], R["z"], R["step"], W["origin"], elementen)}
    try:
        tijdelijk = pad.with_suffix(f".{os.getpid()}.tmp")
        tijdelijk.write_text(json.dumps(uit, separators=(",", ":")), "utf-8")
        os.replace(tijdelijk, pad)
    except OSError as e:  # een schijf waar je alleen van mag lezen: dan de volgende keer weer rekenen
        print("wegdek niet bewaard:", e)
    return uit
