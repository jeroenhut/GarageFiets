"""De grond (15.4): één aaneengesloten oppervlak, met de wegen eruit gesneden.

Tot en met 15.3 lagen er drie dingen over elkaar: een grof raster, langs de weg een fijn net (de berm) en daarop de
zijwegen. Op hellingen en bij haarspeldbochten pasten die niet op elkaar: gras door de weg, gaten, en huizen die op het ene
stonden terwijl je het andere zag. Nu is er één hoogtefunctie, `Grond.y`. Alles gebruikt hem: het gras, de stoep, de zijweg,
de voet van een huis en elk los voorwerp. Onder verharding ligt geen gras meer: dat is eruit gesneden.

  raster(P)  de hoogte op het raster van 5 m, met dezelfde driehoeken als heightAt in web3d/world3d.js
  y(P)       hetzelfde, maar vlak naast de route vloeiend naar het wegdek; ook tussen twee stukken weg op andere hoogte
  tegel(..)  het net van één tegel: fijn langs de weg, grof verderop, met de verharding eruit"""

from __future__ import annotations

import math

import numpy as np

BEREIK = 7.0  # m naast de route waarin de grond naar het wegdek loopt
DIEP = 0.085  # zoveel ligt het gras onder het wegdek van de route
FIJN = 3  # een rastervak langs de weg wordt FIJN x FIJN vakjes
OEVER = 4.5  # m langs het water waarin de grond naar de waterlijn loopt
INZET = 0.08  # het gras loopt zo ver onder de verharding door: dan zie je nooit een kier


class Weglijn:
    """De route als lijn met hoogte en breedte: hoe ver ligt een punt van de wegrand, en hoe hoog is de weg daar?"""

    def __init__(self, rx, rz, ry, rw, tree, brug=None):
        self.P = np.stack([rx, rz], 1).astype(float)
        self.ry, self.rw, self.tree = np.asarray(ry, float), np.asarray(rw, float), tree
        d = np.gradient(self.P, axis=0)
        stap = np.maximum(1e-6, np.linalg.norm(d, axis=1))
        self.tng = d / stap[:, None]
        self.helling = np.clip(np.gradient(self.ry) / stap, -0.35, 0.35)
        self.brug = np.zeros(len(self.ry), bool) if brug is None else np.asarray(brug, bool)

    def _bij(self, p, d, j):
        """Afstand tot de rand en hoogte van het wegdek, gezien vanaf routepunt j."""
        v = p - self.P[j]
        t = (v * self.tng[j]).sum(-1)
        dwars = np.abs(v[..., 0] * self.tng[j][..., 1] - v[..., 1] * self.tng[j][..., 0])
        d = np.where(np.abs(t) < 1.6, dwars, d)
        return d - self.rw[j] / 2, self.ry[j] + self.helling[j] * np.clip(t, -1.6, 1.6)

    def rand(self, p):
        """-> (afstand tot de wegrand, negatief op de weg; dichtstbijzijnde routepunt; hoogte van het wegdek daar)"""
        p = np.atleast_2d(np.asarray(p, float))
        d, j = self.tree.query(p)
        e, y = self._bij(p, d, j)
        return e, j, y

    def ander(self, p, j1, bereik):
        """Hetzelfde voor een ander stuk van de route dat ook vlakbij ligt (haarspeld, kruising met zichzelf)."""
        n = len(self.ry)
        r = bereik + float(self.rw.max()) / 2 + 1.7
        d, j = self.tree.query(p, k=min(n, 48), distance_upper_bound=r)
        d, j = d.reshape(len(p), -1), j.reshape(len(p), -1)
        gat = 1.5 * (bereik + self.rw[j1]) + 6
        goed = np.isfinite(d) & (np.abs(np.minimum(j, n - 1) - j1[:, None]) > gat[:, None])
        eerste = goed.argmax(1)
        rij = np.arange(len(p))
        raak = goed[rij, eerste]
        jj = np.minimum(j[rij, eerste], n - 1)
        e, y = self._bij(p, np.where(raak, d[rij, eerste], 1e9), jj)
        return np.where(raak, e, 1e9), y, jj


class Grond:
    """De hoogte van de grond, overal in de wereld. Voegt het raster, de weg, terrassen onder huizen en oevers samen,
    zodat alles wat op de grond staat dezelfde hoogte gebruikt."""

    def __init__(self, x0, z0, cel, H, weg: Weglijn):
        self.x0, self.z0, self.cel, self.H, self.weg = x0, z0, cel, H, weg
        self.water = None

    def zet_water(self, water, bij):
        """water: [(veelhoek, peil)] met een gewone oever; bij: rastervakken in de buurt van water."""
        from shapely import STRtree, boundary, prepare

        if water:
            v = np.array([q[0] for q in water], dtype=object)
            prepare(v)
            self.water = (STRtree(v), v, boundary(v), np.array([q[1] for q in water], float), bij)

    def _oever(self, P, y):
        """Vlak bij water loopt de grond af tot de waterlijn, en daaronder verder."""
        from shapely import distance, intersects_xy, points

        boom, v, rand, peil, bij = self.water
        c = np.clip(((P[:, 0] - self.x0) / self.cel).astype(int), 0, bij.shape[1] - 1)
        r = np.clip(((P[:, 1] - self.z0) / self.cel).astype(int), 0, bij.shape[0] - 1)
        k = np.flatnonzero(bij[r, c])
        if not len(k):
            return y
        i, w = boom.query_nearest(points(P[k]), max_distance=OEVER, all_matches=False)
        k = k[i]
        s = distance(points(P[k]), rand[w])
        s = np.where(intersects_xy(v[w], P[k, 0], P[k, 1]), -s, s)
        u = np.clip(s / OEVER, 0, 1)
        buiten = (peil[w] + 0.05) * (1 - u * u * (3 - 2 * u)) + y[k] * u * u * (3 - 2 * u)
        binnen = peil[w] - np.minimum(1.2, 0.05 + 0.5 * np.abs(s))
        y[k] = np.where(s < 0, binnen, buiten)
        return y

    def raster(self, P):
        """Hoogte op het raster, per driehoek. Moet gelijk zijn aan `heightAt` in world3d.js, anders zweeft het gras."""
        P = np.atleast_2d(np.asarray(P, float))
        H = self.H
        fx, fz = (P[:, 0] - self.x0) / self.cel, (P[:, 1] - self.z0) / self.cel
        c = np.clip(np.floor(fx).astype(int), 0, H.shape[1] - 2)
        r = np.clip(np.floor(fz).astype(int), 0, H.shape[0] - 2)
        u, v = np.clip(fx - c, 0, 1), np.clip(fz - r, 0, 1)
        a, b, e, d = H[r, c], H[r, c + 1], H[r + 1, c], H[r + 1, c + 1]
        return np.where(u + v <= 1, a + (b - a) * u + (e - a) * v, d + (e - d) * (1 - u) + (b - d) * (1 - v))

    def _los(self, x, z):
        """Eén punt dat niet bij de route of bij water ligt: dan is het gewoon het raster. Bomen en voorwerpen vragen hun hoogte
        een voor een, en voor één punt is numpy traag. None = de volledige berekening is nodig."""
        fx, fz = (x - self.x0) / self.cel, (z - self.z0) / self.cel
        if self.water is not None:
            bij = self.water[4]
            if bij[min(max(int(fz), 0), bij.shape[0] - 1), min(max(int(fx), 0), bij.shape[1] - 1)]:
                return None
        d, j = self.weg.tree.query((x, z))
        if not d - self.weg.rw[j] / 2 > BEREIK + 2:  # ruim: langs de weg telt de afstand dwars, die is iets korter
            return None
        H = self.H
        c, r = min(max(math.floor(fx), 0), H.shape[1] - 2), min(max(math.floor(fz), 0), H.shape[0] - 2)
        u, v = min(max(fx - c, 0.0), 1.0), min(max(fz - r, 0.0), 1.0)
        a, b, e, d = H[r, c], H[r, c + 1], H[r + 1, c], H[r + 1, c + 1]
        if u + v <= 1:
            return float(a + (b - a) * u + (e - a) * v)
        return float(d + (e - d) * (1 - u) + (b - d) * (1 - v))

    def y(self, P, lift=0.0):
        """Hoogte van de grond plus lift. Met lift 0,11 ligt iets precies aan het wegdek van de route vast."""
        P = np.atleast_2d(np.asarray(P, float))
        if len(P) == 1:
            y = self._los(P[0, 0], P[0, 1])
            if y is not None:
                return np.array([y + lift])
        y = self.raster(P).astype(float)
        if self.water is not None:
            y = self._oever(P, y)
        w = self.weg
        e, j, y1 = w.rand(P)
        k = np.flatnonzero((e < BEREIK) & ~w.brug[j])
        if len(k):
            f = lambda e: (np.clip(1 - e / BEREIK, 0, 1) / (np.maximum(0, e) + 0.02)) ** 2
            e2, y2, j2 = w.ander(P[k], j[k], BEREIK)
            a1, a2, b = f(e[k]), np.where(w.brug[j2], 0, f(e2)), 0.045
            y[k] = (a1 * (y1[k] - DIEP) + a2 * (y2 - DIEP) + b * y[k]) / (a1 + a2 + b)
        return y + lift


def terrassen(H, x0, z0, cel, huizen, dist, half, vast):
    """Huizen op een helling staan in het echt op een afgevlakt stuk grond. Zonder dat staat de ene kant op palen en zit de
    andere in de aarde. Past H ter plekke aan. dist: afstand tot de route per rasterpunt; vast: punten die zo moeten blijven."""
    from shapely import distance, points, polygons

    som, gewicht, top = np.zeros(H.shape, np.float32), np.zeros(H.shape, np.float32), np.zeros(H.shape, np.float32)
    lees = Grond(x0, z0, cel, H, None).raster
    R0, R1 = 1.5, 9.0
    n = 0
    for P in huizen:
        P = np.asarray(P, float)
        if len(P) < 3:
            continue
        rand = np.concatenate([np.linspace(a, b, 4, endpoint=False) for a, b in zip(P, np.roll(P, -1, 0))])
        h = lees(rand)
        if np.ptp(h) < 0.35:
            continue
        a, b = P.min(0) - R1, P.max(0) + R1
        c0, r0 = max(0, int((a[0] - x0) / cel)), max(0, int((a[1] - z0) / cel))
        c1, r1 = int((b[0] - x0) / cel) + 2, int((b[1] - z0) / cel) + 2
        sl = np.s_[r0:r1, c0:c1]
        if H[sl].size == 0 or not np.isfinite(dist[sl]).any():
            continue
        gz, gx = np.mgrid[r0 : r0 + H[sl].shape[0], c0 : c0 + H[sl].shape[1]]
        d = distance(polygons(P), points(x0 + gx * cel, z0 + gz * cel))
        t = np.clip((d - R0) / (R1 - R0), 0, 1)
        w = 1 - t * t * (3 - 2 * t)
        som[sl] += w**2 * float(np.median(h))
        gewicht[sl] += w**2
        top[sl] = np.maximum(top[sl], w)
        n += 1
    k = np.flatnonzero((gewicht.ravel() > 0) & ~vast.ravel())
    t = np.clip((dist.ravel()[k] - half.ravel()[k] - 1.0) / 7.0, 0, 1)
    delta = (
        np.clip(som.ravel()[k] / gewicht.ravel()[k] - H.ravel()[k], -3.0, 3.0) * top.ravel()[k] * t * t * (3 - 2 * t)
    )
    H.ravel()[k] += delta
    return n


def _bary(tri, p):
    """Gewichten van punten p in driehoeken tri (x,z)."""
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    v0, v1, v2 = b - a, c - a, p - a
    d = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
    d = np.where(np.abs(d) < 1e-9, 1e-9, d)
    v = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / d
    w = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / d
    return np.clip(np.stack([1 - v - w, v, w], 1), 0, 1)


def uitsnijden(V, F, stukken):
    """Driehoeken F op punten V (N x 2) met de vlakken 'stukken' eruit gesneden.
    -> (gehele driehoeken, nieuwe punten (M x 2), hun driehoek van herkomst, nieuwe driehoeken, ligt het punt op de snijrand)"""
    import mapbox_earcut as earcut
    from shapely import STRtree, boundary, distance, points, polygons, union_all

    from .straatvlak import veelhoeken

    tri = polygons(V[F])
    boom = STRtree(tri)
    s, t = boom.query(stukken, predicate="intersects")
    if not len(t):
        return F, np.zeros((0, 2)), np.zeros(0, int), np.zeros((0, 3), int), np.zeros(0, bool)
    volg = np.argsort(t, kind="stable")
    s, t = s[volg], t[volg]
    uniek, begin = np.unique(t, return_index=True)
    eind = np.r_[begin[1:], len(t)]
    heel = np.ones(len(F), bool)
    pts, bron, idx, rand = [], [], [], []
    n = 0
    for k, a, b in zip(uniek, begin, eind):
        U = stukken[s[a]] if b - a == 1 else union_all([stukken[q] for q in s[a:b]])
        over = tri[k].difference(U)
        if over.area > tri[k].area - 1e-6:
            continue
        heel[k] = False
        for g in veelhoeken(over):
            if g.area < 1e-4:
                continue
            ringen = [np.asarray(g.exterior.coords)[:-1, :2]] + [np.asarray(r.coords)[:-1, :2] for r in g.interiors]
            p = np.concatenate(ringen)
            f = (
                np.array([0, 1, 2])
                if len(p) == 3
                else earcut.triangulate_float64(p, np.cumsum([len(r) for r in ringen]).astype(np.uint32))
            )
            if not len(f):
                continue
            pts.append(p)
            bron.append(np.full(len(p), k))
            idx.append(np.asarray(f, int).reshape(-1, 3) + n)
            rand.append(distance(boundary(U), points(p)) < 1e-5)
            n += len(p)
    if not pts:
        return F[heel], np.zeros((0, 2)), np.zeros(0, int), np.zeros((0, 3), int), np.zeros(0, bool)
    return F[heel], np.concatenate(pts), np.concatenate(bron), np.concatenate(idx), np.concatenate(rand)


def vakken(cellen, fijn):
    """Punten op een rooster van cel/FIJN en driehoeken voor de gegeven rastervakken (rij, kolom); fijn = bool per vak."""
    pts, tri, n = [], [], 0
    for deel, m in ((cellen[~fijn], 1), (cellen[fijn], FIJN)):
        if not len(deel):
            continue
        a, b = np.meshgrid(np.arange(m), np.arange(m), indexing="ij")
        s = FIJN // m
        r = (deel[:, 0, None] * FIJN + a.ravel() * s).ravel()
        c = (deel[:, 1, None] * FIJN + b.ravel() * s).ravel()
        q = np.stack([[r, c], [r + s, c], [r, c + s], [r + s, c + s]], 0).transpose(2, 0, 1)
        pts.append(q.reshape(-1, 2))
        i = np.arange(len(q))[:, None] * 4 + n
        tri += [i + [0, 1, 2], i + [2, 1, 3]]
        n += 4 * len(q)
    P = np.concatenate(pts)
    u, inv = np.unique(P, axis=0, return_inverse=True)
    return u, inv.ravel()[np.concatenate(tri)]


def tegel(grond: Grond, cellen, fijn, dek, vlakken):
    """Eén tegel terrein. cellen: (rij, kolom) van de vakken; fijn: welke daarvan fijn moeten; dek: de verharding (en
    grachten) als lijst vlakken; vlakken: die per soort, voor de hoogte van het gras op de snijrand.
    Draait in een hulpproces (ploeg.py). -> (punten, normalen, driehoeken). De gewone rasterpunten zitten er altijd in, ook onder de weg: daar leest de
    speler de hoogte van de grond uit (heightGrid in web3d/world3d.js)."""
    from .straatvlak import Straatvlak

    rc, F = vakken(cellen, fijn)
    stap = grond.cel / FIJN
    V = np.stack([grond.x0 + rc[:, 1] * stap, grond.z0 + rc[:, 0] * stap], 1)
    Y = grond.y(V)
    heel, nieuw, bron, tri, rand = (
        uitsnijden(V, F, dek) if len(dek) else (F, np.zeros((0, 2)), None, np.zeros((0, 3), int), None)
    )
    if len(nieuw):
        w = _bary(V[F[bron]], nieuw)
        yn = (Y[F[bron]] * w).sum(1)
        if rand.any():
            yn[rand] = grond.y(nieuw[rand]) + Straatvlak.randlift(nieuw[rand], vlakken)
        P = np.concatenate([V, nieuw])
        Y = np.concatenate([Y, yn])
        idx = np.concatenate([heel, tri + len(V)])
    else:
        P, idx = V, heel
    # normaal: uit de helling van de grond zelf
    s = 1.2
    dx = (grond.y(P + [s, 0]) - grond.y(P - [s, 0])) / (2 * s)
    dz = (grond.y(P + [0, s]) - grond.y(P - [0, s])) / (2 * s)
    N = np.stack([-dx, np.ones(len(P)), -dz], 1)
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    return np.stack([P[:, 0], Y, P[:, 1]], 1), N, idx.ravel()


def kleuren(grond: Grond, C, V):
    """Kleur van punten V (x, y, z) uit de kleur per rasterpunt C."""
    from scipy.ndimage import map_coordinates

    waar = [(V[:, 2] - grond.z0) / grond.cel, (V[:, 0] - grond.x0) / grond.cel]
    return np.stack([map_coordinates(C[..., k], waar, order=1, mode="nearest") for k in range(3)], 1)
