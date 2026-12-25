"""Welke huizen vormen samen één rij? Muur aan muur, ongeveer even groot en in dezelfde richting.

Zo'n rij krijgt één ontwerp, één dak en één bouwperiode (bouwboek.kies). Een vak op de kaart is daar geen goede maat voor:
de grens daarvan loopt dwars door rijen heen."""

import numpy as np
from shapely import STRtree

RAND = 0.3  # m: zoveel mag er tussen twee muren zitten


def vind(vormen, namen):
    """vormen: veelhoeken (of None), namen: vaste sleutels. -> lijst met per huis None of de gedeelde rij (dict)."""
    uit = [None] * len(vormen)
    goed = [i for i, v in enumerate(vormen) if v is not None and not v.is_empty and 32 < v.area < 320]
    if len(goed) < 2:
        return uit
    V = [vormen[i] for i in goed]
    opp = np.array([v.area for v in V])
    hoek, span = np.zeros(len(V)), np.zeros(len(V))
    for k, v in enumerate(V):
        p = np.asarray(v.minimum_rotated_rectangle.exterior.coords)[:3]
        a, b = p[1] - p[0], p[2] - p[1]
        hoek[k] = np.degrees(np.arctan2(a[1], a[0])) % 90
        span[k] = min(np.hypot(*a), np.hypot(*b))
    wijd = [v.buffer(RAND, join_style='mitre') for v in V]
    baas = list(range(len(V)))

    def top(k):
        while baas[k] != k:
            baas[k] = baas[baas[k]]
            k = baas[k]
        return k

    for a, b in zip(*STRtree(wijd).query(wijd, predicate='intersects')):
        if a >= b or not 0.55 < opp[a] / opp[b] < 1.8:
            continue
        d = abs(hoek[a] - hoek[b])
        if min(d, 90 - d) > 9:
            continue
        raak = wijd[a].intersection(wijd[b])
        if raak.length / 2 - 2 * RAND >= 3.0:  # een gedeelde muur, niet alleen een hoek
            baas[top(a)] = top(b)
    groep = {}
    for k in range(len(V)):
        groep.setdefault(top(k), []).append(k)
    for g in groep.values():
        if len(g) < 2:
            continue
        rij = dict(
            naam=min(str(namen[goed[k]]) for k in g),
            aantal=len(g),
            opp=float(np.median(opp[g])),
            span=float(np.median(span[g])),
            cen=np.mean([V[k].centroid.coords[0] for k in g], axis=0),
            keus={},  # gebruik -> eerste Plan, gevuld door bouwboek.kies
        )
        for k in g:
            uit[goed[k]] = rij
    return uit
