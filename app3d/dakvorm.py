"""Van kale overheidsgebouwen naar huizen. De gegevens (gebouwdata.py) zijn dozen met een dak: geen ramen, geen
overstek, geen schoorsteen, geen kleur. Hier krijgen ze die, met dezelfde gevels en materialen als de andere huizen.

- voeg_samen: echte gebouwen en OpenStreetMap aan elkaar koppelen (vorm van de een, naam en functie van de ander);
- Vorm: één gebouw met echte dakvlakken, en wat daarvan te tekenen is: gevelstukken, sprongen in het dak, dak.

Alles in het lokale stelsel van de wereld: x = oost, z = zuid (P = [x, z]), hoogte boven de grond van het gebouw.
"""

from __future__ import annotations

import math
import zlib

import numpy as np

from shapely import GEOSException

from .buildings import Out
from .gebouwdata import samen

HOUD_OSM = {'church', 'cathedral', 'chapel', 'basilica', 'greenhouse', 'roof', 'ruins', 'construction', 'carport'}
OP = np.array([0.0, 1.0, 0.0])


def _nummer(g):
    return zlib.crc32(f"{g['bron']}:{g['id']}".encode())


class Vorm:
    """Echte dakvlakken van één gebouw. vlakken = [(polygoon in x/z, a, b, c)], hoogte = a*x + b*z + c."""

    def __init__(self, vlakken, jaar=None, bron=''):
        self.v, self.jaar, self.bron = vlakken, jaar, bron
        omtrek = samen([p for p, *_ in vlakken], 0.05)
        delen = [p.simplify(0.06) for p in getattr(omtrek, 'geoms', [omtrek])]
        self.delen = [p for p in delen if p.geom_type == 'Polygon' and p.area > 4]

    @classmethod
    def van(cls, g, F):
        """Maakt van een gemeten gebouw (zie gebouwdata.py) dakvlakken in de meters van deze wereld."""
        from shapely import Polygon

        x0, z0 = F.xz(np.array([g['o'][1]]), np.array([g['o'][0]]))
        k = math.cos(math.radians(F.lat0)) / math.cos(math.radians(g['o'][1]))
        uit = []
        for ringen, (a, b, c) in g['v']:
            r = [np.array(q, float) * [k, -1] + [x0[0], z0[0]] for q in ringen]
            p = Polygon(r[0], r[1:])
            p = p if p.is_valid else p.buffer(0)
            a, b = a / k, -b
            for q in getattr(p, 'geoms', [p]):
                if q.geom_type == 'Polygon' and q.area > 0.4:
                    uit.append((q, a, b, c - a * x0[0] - b * z0[0]))
        return cls(uit, g.get('jaar'), g['bron'])

    def deel(self, i):
        """Een gebouw dat uit losse stukken bestaat, wordt per stuk getekend."""
        if len(self.delen) == 1:
            return self
        omtrek = self.delen[i].buffer(0.1)
        d = Vorm.__new__(Vorm)
        d.v = [w for w in self.v if omtrek.contains(w[0].representative_point())]
        d.jaar, d.bron, d.delen = self.jaar, self.bron, [self.delen[i]]
        return d

    def schuif(self, dx, dz):
        from shapely.affinity import translate

        self.v = [(translate(p, dx, dz), a, b, c - a * dx - b * dz) for p, a, b, c in self.v]
        self.delen = [translate(p, dx, dz) for p in self.delen]

    @property
    def ring(self):
        """Omtrek als punten, met de klok mee gezien vanaf de kaart zoals OSM het ook kan leveren (niet gesloten)."""
        return np.array(self.delen[0].exterior.coords)[:-1]

    def hoogte(self, p, vlak):
        return vlak[1] * p[0] + vlak[2] * p[1] + vlak[3]

    def top(self):
        return max(
            float((a * np.array(p.exterior.xy[0]) + b * np.array(p.exterior.xy[1]) + c).max()) for p, a, b, c in self.v
        )

    def profiel(self, a, b, n, diep=0.07, zonder=None):
        """Daklijn boven de lijn a-b, iets naar binnen (-n) gemeten: [(u0, u1, h0, h1)], u in meters vanaf a.
        Waar geen dak is, ontbreekt een stuk."""
        from shapely import LineString

        L = float(np.linalg.norm(b - a))
        if L < 0.05:
            return []
        t = (b - a) / L
        lijn = LineString([a - n * diep, b - n * diep])
        x0, z0, x1, z1 = lijn.bounds
        stuk = []
        for i, w in enumerate(self.v):
            q = w[0].bounds
            if i == zonder or q[0] > x1 + 0.05 or q[2] < x0 - 0.05 or q[1] > z1 + 0.05 or q[3] < z0 - 0.05:
                continue
            try:
                s = lijn.intersection(w[0])
            except GEOSException:
                continue
            for g in getattr(s, 'geoms', [s]):
                if g.geom_type == 'LineString' and g.length > 0.04:
                    u = sorted(float((np.array(c) - a) @ t) for c in (g.coords[0], g.coords[-1]))
                    stuk.append((max(0, u[0]), min(L, u[1]), w))
        if not stuk:
            return []
        rand = [0.0, L]
        for u in sorted({round(u, 3) for s in stuk for u in s[:2]}):
            if min(abs(u - r) for r in rand) > 0.09:
                rand.append(u)
        rand.sort()
        uit = []
        for u0, u1 in zip(rand[:-1], rand[1:]):
            m = (u0 + u1) / 2
            hier = [s[2] for s in stuk if s[0] - 0.02 <= m <= s[1] + 0.02]
            if not hier:
                continue
            w = max(hier, key=lambda w: self.hoogte(a + t * m, w))
            uit.append((u0, u1, float(self.hoogte(a + t * u0, w)), float(self.hoogte(a + t * u1, w))))
        return uit

    def gevels(self, a, b, n):
        """Buitengevel opdelen waar de daklijn verspringt -> [(u0, u1, goothoogte, daklijn)]."""
        L, uit = float(np.linalg.norm(b - a)), []
        lijn = self.profiel(a, b, n)
        if not lijn:
            return []
        lijn[0] = (0.0, *lijn[0][1:])
        lijn[-1] = (lijn[-1][0], L, *lijn[-1][2:])
        groep = [lijn[0]]
        for s in lijn[1:]:
            if abs(groep[-1][3] - s[2]) < 0.8:
                groep.append(s)
            else:
                uit.append(groep)
                groep = [s]
        uit.append(groep)
        return [(g[0][0], g[-1][1], min(min(s[2:]) for s in g), g) for g in uit]


def geveltop(o: Out, a, t, n, basis, laag, lijn, st, *, ramen):
    """Het stuk muur tussen de goot en de daklijn (topgevel), met ramen als er ruimte is. basis = hoogte van de grond."""
    a3, t3, n3 = np.array([a[0], 0, a[1]]), np.array([t[0], 0, t[1]]), np.array([n[0], 0, n[1]])
    hout = st.get('wood_top') and not st['plain']
    mat, kleur = ('eu_lariks', np.array([0.85, 0.78, 0.68])) if hout else (st['wall'], st['tint'])
    for u0, u1, h0, h1 in lijn:
        if max(h0, h1) - laag < 0.03:
            continue
        p = [a3 + t3 * u0 + OP * (basis + laag), a3 + t3 * u1 + OP * (basis + laag)]
        p += [a3 + t3 * u1 + OP * (basis + max(h1, laag)), a3 + t3 * u0 + OP * (basis + max(h0, laag))]
        o.quad(mat, *p, kleur, [(u0, p[0][1]), (u1, p[1][1]), (u1, p[2][1]), (u0, p[3][1])])
    if not ramen or st['plain']:
        return
    top = max(max(s[2:]) for s in lijn)
    hoogte_op = lambda u: next(
        (s[2] + (s[3] - s[2]) * (u - s[0]) / max(s[1] - s[0], 1e-6) for s in lijn if s[0] <= u <= s[1]), laag
    )
    us = np.arange(lijn[0][0] + 0.2, lijn[-1][1], 0.2)
    if not len(us):
        return
    hs = np.array([hoogte_op(u) for u in us])
    y = laag + 0.55
    while y + 1.35 < top and y - laag < 12:
        vrij = us[hs > y + 1.5]
        if len(vrij) and np.ptp(vrij) > 1.3:
            k = max(1, min(4, int(np.ptp(vrij) / 3.0)))
            for i in range(k):
                u = vrij[0] + np.ptp(vrij) * (i + 0.5) / k
                raam(o, a3 + t3 * u + OP * (basis + y), t3, n3, 0.95, 1.2, st)
        y += 2.9


def raam(o, c, t, n, w, h, st):
    """Eén raam met kozijn. c = midden onder."""
    lijst, glas = st['trim'], np.array([0.10, 0.12, 0.14])
    o.box('trim', c + OP * h / 2 + n * 0.035, t, n, w + 0.16, h + 0.16, 0.07, lijst)
    o.quad(
        'glass',
        c - t * w / 2 + n * 0.08,
        c + t * w / 2 + n * 0.08,
        c + t * w / 2 + OP * h + n * 0.08,
        c - t * w / 2 + OP * h + n * 0.08,
        glas,
    )
    o.box('trim', c + OP * h / 2 + n * 0.09, t, n, 0.05, h, 0.03, lijst)


def binnenmuren(o: Out, vorm: Vorm, basis, st, rng, *, ver, facade):
    """Muren waar het dak verspringt: opbouw, dakkapel, hoger deel. Ook de muren van een binnenplaats."""
    from shapely.geometry.polygon import orient

    rand = vorm.delen[0].exterior
    for i, w in enumerate(vorm.v):
        for r in (w0 := orient(w[0])).interiors, [w0.exterior]:
            for q in r:
                p = np.array(q.coords)
                for a, b in zip(p[:-1], p[1:]):
                    L = float(np.linalg.norm(b - a))
                    if L < 0.12:
                        continue
                    t = (b - a) / L
                    n = np.array([t[1], -t[0]])  # naar buiten
                    if rand.distance(_punt((a + b) / 2)) < 0.12 and rand.distance(_punt(a * 0.8 + b * 0.2)) < 0.12:
                        continue
                    buur = vorm.profiel(a, b, -n, 0.07, zonder=i) or [(0, L, 0.0, 0.0)]
                    a3, t3, n3 = _drie(a), _drie(t), _drie(n)
                    for u0, u1, h0, h1 in buur:
                        e0, e1 = (float(vorm.hoogte(a + t * u, w)) for u in (u0, u1))
                        h0, h1 = min(h0, e0), min(h1, e1)
                        hoog, breed = (e0 + e1 - h0 - h1) / 2, u1 - u0
                        if hoog < 0.03 or breed < 0.05:
                            continue
                        # van buiten gezien loopt de muur van b naar a
                        l3, r3 = a3 + t3 * u1, a3 + t3 * u0
                        opbouw = hoog < 2.6 and breed < 5.5 and h0 + h1 > 3 and not st['plain']
                        if (
                            hoog >= 2.5
                            and breed > 2.4
                            and not ver
                            and abs(h0 - h1) < 0.4
                            and abs(e0 - e1) < 0.4
                            and not st['plain']
                        ):
                            facade(
                                o,
                                l3[[0, 2]],
                                r3[[0, 2]],
                                basis + min(h0, h1),
                                basis + min(e0, e1),
                                n,
                                st,
                                rng,
                                detailed=True,
                                street=False,
                                door=False,
                            )
                            continue
                        mat, kleur = (
                            ('eu_zink', np.array([0.42, 0.43, 0.45]))
                            if hoog < 0.3
                            else ('eu_delen', st['trim'])
                            if opbouw
                            else (st['wall'], st['tint'])
                        )
                        o.quad(
                            mat,
                            l3 + OP * (basis + h1),
                            r3 + OP * (basis + h0),
                            r3 + OP * (basis + e0),
                            l3 + OP * (basis + e1),
                            kleur,
                            [(0, basis + h1), (breed, basis + h0), (breed, basis + e0), (0, basis + e1)],
                        )
                        if opbouw and not ver and hoog > 0.95 and breed > 1.0 and abs(h0 - h1) < 0.3:
                            k = max(1, int(breed / 1.7))
                            for j in range(k):
                                c = l3 + (r3 - l3) * (j + 0.5) / k + OP * (basis + max(h0, h1) + 0.22)
                                raam(o, c, -t3, n3, min(1.35, breed / k - 0.35), min(1.25, hoog - 0.42), st)


def _punt(p):
    from shapely import Point

    return Point(p)


def _drie(p):
    return np.array([p[0], 0.0, p[1]])


def overstek(poly, uit):
    """Rand per zijde naar buiten schuiven; uit = meters per zijde. Naast een zijde die blijft liggen (nok, kilkeper)
    loopt het vlak gewoon door in zijn eigen richting, zodat twee dakvlakken op elkaar blijven aansluiten."""
    from shapely import Polygon

    p = np.array(poly.exterior.coords)[:-1]
    n = len(p)
    t = np.roll(p, -1, 0) - p
    L = np.linalg.norm(t, axis=1)
    t = t / np.maximum(L, 1e-9)[:, None]
    nm = np.column_stack([t[:, 1], -t[:, 0]])  # buiten bij een ring tegen de klok in
    nieuw = []
    grens = 3.2 * max(uit) if len(uit) else 0
    for i in range(n):
        j = i - 1
        d0, d1 = uit[j], uit[i]
        if d0 == 0 and d1 == 0:
            nieuw.append(p[i])
            continue
        kruis = t[j][0] * t[i][1] - t[j][1] * t[i][0]
        q0, q1 = p[i] + nm[j] * d0, p[i] + nm[i] * d1
        if abs(kruis) > 0.17:
            w = q1 - q0
            s = (w[0] * t[i][1] - w[1] * t[i][0]) / kruis
            q = q0 + t[j] * s
            if np.linalg.norm(q - p[i]) < grens:
                nieuw.append(q)
                continue
        nieuw += [q0] if np.allclose(q0, q1) else [q0, q1]
    r = Polygon(nieuw, [h.coords for h in poly.interiors])
    return r if r.is_valid and 0.9 * poly.area < r.area < 4 * poly.area + 8 else None


def dak(o: Out, vorm: Vorm, basis, st, kleur, plat, rng, *, breed, dicht, buur, zonnig=0.0):
    """Dakvlakken met overstek, goot, windveer, dakrand, schoorsteen, dakraam en zonnepanelen.
    kleur/plat = tint van schuine en platte vlakken, breed = overstek in meters, dicht = details die je van dichtbij ziet,
    buur(punten) = staat daar een ander gebouw?"""
    import mapbox_earcut as earcut
    from shapely.geometry.polygon import orient

    rand = vorm.delen[0].exterior
    schuin_opp = 0
    vlakken = []
    for w in vorm.v:
        poly, A, B, C = w
        helling = math.hypot(A, B)
        schuin = helling > 0.09
        poly = orient(poly)
        p = np.array(poly.exterior.coords)[:-1]
        t = np.roll(p, -1, 0) - p
        L = np.linalg.norm(t, axis=1)
        t = t / np.maximum(L, 1e-9)[:, None]
        n = np.column_stack([t[:, 1], -t[:, 0]])
        buiten = np.array(
            [
                L[i] > 0.15 and all(rand.distance(_punt(p[i] + t[i] * L[i] * f)) < 0.13 for f in (0.15, 0.5, 0.85))
                for i in range(len(p))
            ]
        )
        for i in np.flatnonzero(buiten):  # geen overstek in het huis van de buren
            q = p[i] + t[i] * L[i] * np.array([[0.12], [0.5], [0.88]]) + n[i] * (breed + 0.12)
            if buur(q).any():
                buiten[i] = False
        vlak = overstek(poly, [breed if b and schuin else 0.0 for b in buiten]) if schuin and buiten.any() else None
        vlak = orient(vlak) if vlak is not None else poly
        h = lambda q, A=A, B=B, C=C: basis + A * q[..., 0] + B * q[..., 1] + C
        ringen = [np.array(r.coords)[:-1] for r in (vlak.exterior, *vlak.interiors)]
        punten = np.concatenate(ringen)
        tri = earcut.triangulate_float64(punten, np.cumsum([len(r) for r in ringen]).astype(np.uint32))
        if not len(tri):
            continue
        if schuin:
            schuin_opp += poly.area
            op = np.array([A, B]) / helling
            v = punten @ op * math.sqrt(1 + helling**2)
            u = punten @ np.array([-op[1], op[0]])
            uv = np.column_stack([u - u.min(), v - v.min()])
        else:
            uv = punten
        lift = 0.05 if schuin else 0.0
        pos = np.column_stack([punten[:, 0], h(punten) + lift, punten[:, 1]])
        for k in range(0, len(tri), 3):
            i, j, m = (int(q) for q in tri[k : k + 3])
            if np.cross(pos[j] - pos[i], pos[m] - pos[i])[1] < 0:
                j, m = m, j
            o.tri(
                st['roof'] if schuin else 'eu_zink',
                [pos[i], pos[j], pos[m]],
                [tuple(uv[i]), tuple(uv[j]), tuple(uv[m])],
                kleur if schuin else plat,
            )
        vlakken.append((w, poly, helling, p, t, n, L, buiten))
        # randen: boeiboord en goot langs de onderkant, windveer langs de schuine kant, opstaande rand om een plat dak
        for i in np.flatnonzero(buiten):
            a, b = p[i], p[i] + t[i] * L[i]
            t3, n3 = _drie(t[i]), _drie(n[i])
            ha, hb = float(h(a)), float(h(b))
            if not schuin:
                m = _drie((a + b) / 2) + OP * ((ha + hb) / 2 + 0.12) - n3 * 0.12
                o.box(st['wall'], m, -t3, n3, L[i], 0.42, 0.25, st['tint'])
                if dicht:
                    o.box('eu_zink', m + OP * 0.23, -t3, n3, L[i] + 0.04, 0.05, 0.31, np.array([0.5, 0.52, 0.54]))
                continue
            zak = float(A * n[i][0] + B * n[i][1]) * breed  # het vlak daalt verder in het overstek
            a3, b3 = _drie(a + n[i] * breed), _drie(b + n[i] * breed)
            o.quad(
                'trim',
                b3 + OP * (hb + zak - 0.17),
                a3 + OP * (ha + zak - 0.17),
                a3 + OP * (ha + zak + 0.06),
                b3 + OP * (hb + zak + 0.06),
                st['trim'],
            )
            if dicht and abs(ha - hb) < 0.06 * L[i] and L[i] > 1.2:
                m = (a3 + b3) / 2 + OP * ((ha + hb) / 2 + zak - 0.03) + n3 * 0.06
                o.box('eu_zink', m, -t3, n3, L[i], 0.11, 0.13, np.array([0.45, 0.47, 0.49]))
    if st['plain'] or not vlakken:
        return
    jaar = vorm.jaar
    # schoorsteen op de nok
    if schuin_opp > 22 and rng.random() < (0.72 if not jaar or jaar < 1995 else 0.22):
        nok = []
        for w, poly, helling, p, t, n, L, buiten in vlakken:
            if helling > 0.25:
                for i in range(len(p)):
                    a, b = p[i], p[i] + t[i] * L[i]
                    if not buiten[i] and L[i] > 1.6 and abs(vorm.hoogte(a, w) - vorm.hoogte(b, w)) < 0.05 * L[i]:
                        nok.append((float(vorm.hoogte(a, w)) + 0.05 * L[i], a, b, n[i], t[i], w))
        if nok:
            _, a, b, n1, t1, w = max(nok, key=lambda s: s[0])
            c = a + (b - a) * rng.uniform(0.18, 0.82) - n1 * 0.55
            y = basis + float(vorm.hoogte(c, w))
            o.box(st['wall'], _drie(c) + OP * (y + 0.25), _drie(t1), _drie(n1), 0.62, 1.7, 0.62, st['tint'], True)
            o.box(
                'concrete', _drie(c) + OP * (y + 1.13), _drie(t1), _drie(n1), 0.78, 0.09, 0.78, np.ones(3) * 0.5, True
            )
            o.rook.append([round(float(c[0]), 2), round(y + 1.18, 2), round(float(c[1]), 2)])
    if not dicht:
        return
    # dakramen en zonnepanelen: plat op het vlak
    for w, poly, helling, p, t, n, L, buiten in vlakken:
        if not 0.25 < helling < 1.6 or poly.area < 16:
            continue
        op = np.array([w[1], w[2]]) / helling
        dwars = np.array([-op[1], op[0]])
        zon = float(-op[1])  # z = zuid: het vlak kijkt naar het zuiden als het naar het noorden oploopt
        cos = 1 / math.sqrt(1 + helling**2)
        binnen = poly.buffer(-0.55)
        if binnen.is_empty:
            continue
        m = np.array(binnen.representative_point().coords[0])

        def plaat(c, bw, bh, mat, kl, op_=0.1, op=op, dwars=dwars, cos=cos, w=w):
            q = [c + dwars * bw / 2 * i + op * bh * cos / 2 * j for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            q = [_drie(s) + OP * (basis + vorm.hoogte(s, w) + op_) for s in q]
            if np.cross(q[1] - q[0], q[2] - q[0])[1] < 0:
                q = [q[1], q[0], q[3], q[2]]
            o.quad(mat, *q, kl)

        past = lambda c, bw, bh, op=op, dwars=dwars, cos=cos, binnen=binnen: binnen.contains(
            _vier(c, dwars * bw / 2, op * bh * cos / 2)
        )
        if zon > 0.25 and rng.random() < zonnig:
            x0, z0, x1, z1 = binnen.bounds
            straal = math.hypot(x1 - x0, z1 - z0) / 2
            midden = np.array([(x0 + x1) / 2, (z0 + z1) / 2])
            goed = []
            for i in np.arange(-straal, straal, 1.08):
                for j in np.arange(-straal, straal, 1.72):
                    c = midden + dwars * i + op * j * cos
                    if past(c, 1.04, 1.68):
                        goed.append((round(j, 2), c))
            rijen = sorted({j for j, _ in goed})[: int(rng.integers(1, 4))]
            gekozen = [c for j, c in goed if j in rijen][:24]
            for c in gekozen:
                plaat(c, 1.05, 1.69, 'metal', np.array([0.16, 0.17, 0.19]), 0.11)
                plaat(c, 0.99, 1.63, 'glass', np.array([0.025, 0.035, 0.075]), 0.125)
            if len(gekozen) > 3:
                continue
        if rng.random() < 0.34:
            for s in (-1.3, 1.3) if poly.area > 45 and rng.random() < 0.6 else (0.0,):
                c = m + dwars * s
                if past(c, 0.95, 1.3):
                    plaat(c, 0.95, 1.3, 'metal', np.array([0.12, 0.12, 0.13]), 0.1)
                    plaat(c, 0.78, 1.12, 'glass', np.array([0.09, 0.12, 0.15]), 0.13)


def _vier(c, u, v):
    from shapely import Polygon

    return Polygon([c - u - v, c + u - v, c + u + v, c - u + v])


def opbouw_plat(o: Out, vorm: Vorm, basis, rng):
    """Grote platte daken zijn niet leeg: koelkasten, luiken en lichtkoepels."""
    for poly, a, b, c in vorm.v:
        if math.hypot(a, b) > 0.09 or poly.area < 120:
            continue
        binnen = poly.buffer(-2.2)
        if binnen.is_empty:
            continue
        x0, z0, x1, z1 = binnen.bounds
        for _ in range(min(9, int(poly.area / 110))):
            q = np.array([rng.uniform(x0, x1), rng.uniform(z0, z1)])
            if not binnen.contains(_punt(q)):
                continue
            y = basis + a * q[0] + b * q[1] + c
            h = float(rng.choice([0.35, 0.35, 1.1, 1.5]))
            maat = 1.2 if h < 0.5 else float(rng.uniform(1.4, 2.6))
            r = math.radians(rng.choice([0, 90]))
            t, n = np.array([math.cos(r), 0, math.sin(r)]), np.array([-math.sin(r), 0, math.cos(r)])
            mat, kl = ('glass', np.array([0.5, 0.55, 0.6])) if h < 0.5 else ('metal', np.array([0.62, 0.64, 0.66]))
            o.box(mat, _drie(q) + OP * (y + h / 2), t, n, maat, h, maat, kl, True)


def tijdvak(st, jaar, rng):
    """Bouwjaar bepaalt ramen, luiken en kozijnen. Kleur en materiaal blijven van de streek."""
    if not jaar or st['plain']:
        return
    if jaar >= 2005:
        st.update(win_w=rng.uniform(1.5, 2.1), win_h=rng.uniform(1.75, 2.1), panes=1, shutters=False, wood_top=False)
        st.update(trim=np.array([0.05, 0.055, 0.06]) if rng.random() < 0.65 else st['trim'], accent='')
    elif 1950 <= jaar < 1985:
        st.update(win_w=rng.uniform(1.45, 1.95), win_h=rng.uniform(1.25, 1.45), panes=1)
        if st.get('zone') in ('laagland', 'noordzee', 'brits', 'midden', 'noords', 'baltisch', 'oost'):
            st['shutters'] = False
    elif jaar < 1920:
        st.update(win_w=min(st['win_w'], 1.1), win_h=rng.uniform(1.55, 1.8), panes=2)


# --- koppelen aan OpenStreetMap --------------------------------------------------------------------------------------


def doorsnede(p, q):
    """Oppervlak dat twee gebouwen delen. Gemeten omtrekken raken zichzelf soms; dan eerst repareren, en lukt ook dat niet,
    dan telt dit paar niet mee (tot en met 15.1 stopte de hele bouw op zo'n huis: 'side location conflict')."""
    from shapely import make_valid

    try:
        return p.intersection(q).area
    except GEOSException:
        try:
            return make_valid(p).intersection(make_valid(q), grid_size=0.01).area
        except GEOSException:
            return 0.0


def voeg_samen(gebouwen, echte, F):
    """gebouwen = [(punten, tags, osm-nummer)] uit OpenStreetMap, echte = lijst uit gebouwdata.verzamel.
    -> (nieuwe lijst, {sleutel: Vorm}, telling). Tags met 'gf_vorm' verwijzen naar een Vorm."""
    from shapely import GEOSException, Polygon, STRtree

    def vlak(p):
        try:
            q = Polygon(p) if len(p) >= 4 else None
            q = q if q is None or q.is_valid else q.buffer(0)
            return q if q is not None and q.area > 1 else None
        except (GEOSException, ValueError):
            return None

    osm = [(i, vlak(g[0])) for i, g in enumerate(gebouwen)]
    osm = [(i, p) for i, p in osm if p is not None]
    boom = STRtree([p for _, p in osm]) if osm else None
    telling = dict(dak=0, hoogte=0, erbij=0)
    weg, erbij, vormen, bezet = set(), [], {}, []

    def raak(p):
        """OSM-gebouwen onder p -> [(overlap m2, plek in 'osm')], grootste eerst."""
        if boom is None:
            return []
        r = [(doorsnede(osm[k][1], p), int(k)) for k in boom.query(p, predicate='intersects')]
        return sorted((s for s in r if s[0] > 0.5), reverse=True)

    for g in echte:
        if 'v' not in g:
            continue
        try:
            heel = Vorm.van(g, F)
            delen = [(d, heel.deel(d), p) for d, p in enumerate(heel.delen)]
        except (GEOSException, ValueError):  # onbruikbaar dak: dan maar het huis uit OpenStreetMap
            continue
        for d, v, p in delen:
            if not v.v:
                continue
            r = raak(p)
            t = dict(gebouwen[osm[r[0][1]][0]][1]) if r and r[0][0] > 0.3 * min(p.area, osm[r[0][1]][1].area) else {}
            if t.get('building') in HOUD_OSM or t.get('amenity') == 'place_of_worship':
                continue
            for opp, k in r:
                if opp > 0.5 * osm[k][1].area and gebouwen[osm[k][0]][1].get('building') not in HOUD_OSM:
                    weg.add(osm[k][0])
            if not t:
                telling['erbij'] += 1
            t.setdefault('building', g.get('soort') or 'yes')
            nummer = _nummer(g) + d
            t.update(gf_vorm=nummer, gf_source=g['bron'])
            if g.get('jaar'):
                t.setdefault('start_date', str(g['jaar']))
            vormen[nummer] = v
            erbij.append((np.vstack([v.ring, v.ring[:1]]), t, nummer))
            bezet.append(p)
            telling['dak'] += 1

    bezet_boom = STRtree(bezet) if bezet else None
    beste = {}
    for g in echte:
        if 'r' not in g:
            continue
        x0, z0 = F.xz(np.array([g['o'][1]]), np.array([g['o'][0]]))
        k = math.cos(math.radians(F.lat0)) / math.cos(math.radians(g['o'][1]))
        ring = np.array(g['r'], float) * [k, -1] + [x0[0], z0[0]]
        p = vlak(np.vstack([ring, ring[:1]]))
        if p is None or (bezet_boom is not None and len(bezet_boom.query(p, predicate='intersects'))):
            continue
        r = raak(p)
        if not r:
            if p.area >= 16:
                t = _hoogte_tags({'building': g.get('soort') or 'yes'}, g)
                erbij.append((np.vstack([ring, ring[:1]]), t, _nummer(g)))
                telling['erbij'] += 1
            continue
        for opp, i in r:
            if opp > 0.4 * osm[i][1].area and opp > beste.get(osm[i][0], (0,))[0]:
                beste[osm[i][0]] = (opp, g)
    lijst = []
    for i, (pts, t, oid) in enumerate(gebouwen):
        if i in weg:
            continue
        if i in beste:
            t = _hoogte_tags(dict(t), beste[i][1])
            telling['hoogte'] += 1
        lijst.append((pts, t, oid))
    return lijst + erbij, vormen, telling


def _hoogte_tags(t, g):
    """Gemeten hoogte en dergelijke als OSM-waarden; wat iemand zelf in OSM heeft gezet gaat voor."""
    if not (t.get('height') or t.get('building:levels')):
        if g.get('goot') and g.get('nok'):
            t['height'] = f"{g['nok']:.2f}"
            if g['nok'] - g['goot'] < 0.7:
                t.setdefault('roof:shape', 'flat')
            else:
                t['roof:height'] = f"{g['nok'] - g['goot']:.2f}"
            t['gf_source'] = g['bron']
        elif g.get('hoogte'):
            t.update(height=f"{g['hoogte']:.2f}", gf_source=g['bron'], gf_streekdak='1')
        elif g.get('lagen'):
            t.update({'building:levels': str(int(g['lagen'])), 'gf_source': g['bron']})
    if t.get('building') in (None, 'yes') and g.get('soort'):
        t['building'] = g['soort']
    for van, naar in (('jaar', 'start_date'), ('muur', 'building:material'), ('dak', 'roof:material')):
        if g.get(van):
            t.setdefault(naar, str(g[van]))
    return t


def veilig(doe, *a, **k):
    """Aankleden mag nooit het bouwen van een hele wereld stoppen: lukt een onderdeel niet, dan mist dat ene onderdeel."""
    from shapely import GEOSException

    try:
        doe(*a, **k)
        return True
    except (GEOSException, ValueError, IndexError, ZeroDivisionError) as e:
        print(f'Gebouw: {doe.__name__} overgeslagen ({str(e)[:80]})')
        return False


def kaal_dak(o: Out, vorm: Vorm, basis, st, kleur):
    """Alleen de dakvlakken zelf, voor als dak() er niet uitkomt."""
    import mapbox_earcut as earcut

    for poly, A, B, C in vorm.v:
        p = np.array(poly.exterior.coords)[:-1]
        tri = earcut.triangulate_float64(p, np.array([len(p)], np.uint32))
        if not len(tri):
            continue
        q = p[tri]
        v = np.column_stack([q[:, 0], basis + A * q[:, 0] + B * q[:, 1] + C, q[:, 1]])
        for i in range(0, len(v), 3):
            if np.cross(v[i + 1] - v[i], v[i + 2] - v[i])[1] < 0:
                v[[i + 1, i + 2]] = v[[i + 2, i + 1]]
        o.tri(st['roof'], list(v), [(x[0], x[2]) for x in v], kleur)
