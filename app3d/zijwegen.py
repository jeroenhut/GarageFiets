"""Zijwegen: alle OSM-wegen in de corridor behalve de route zelf.

Per weg een doorlopend lint met afgeronde knikken, dwars vlak gelegd terrein eronder, en een rand die bij de weg past:
asfalt met grindberm buiten de kom, stoep met band in de kom, karrenspoor met grasstrook, klinkers. Op de aansluiting
met de route ligt een vlak met afgeronde hoeken. Elk soort oppervlak is een eigen mesh in de tegel (SURFACES), zodat
de speler er het juiste materiaal op legt (materialFor in web3d/world3d.js).

De speler maakt van deze meshes ook het masker dat gras en struiken van de zijwegen houdt (web3d/wegmasker.js).
"""

from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter1d, map_coordinates
from scipy.spatial import cKDTree

from . import osm3d

# meshnamen; 'marks' = belijning, 'shoulders' = grindberm (geen rijvlak)
SURFACES = ("roads", "tracks", "setts", "pavement", "shoulders", "marks")
LIFT = {"roads": 0.11, "setts": 0.10, "tracks": 0.085}  # m boven het terrein
DETAIL = 160.0  # m van de route: tot hier rand, stoep en belijning
NOT_BUILT = ("proposed", "construction", "razed", "abandoned", "elevator", "corridor", "platform")
MARKED = ("primary", "secondary", "tertiary", "trunk", "motorway")
STREETS = (*MARKED, "unclassified", "residential", "living_street", "road")
WHITE = (0.93, 0.93, 0.90)
RANG = dict(motorway=6, trunk=5, primary=5, secondary=4, tertiary=3, unclassified=2, road=2, residential=1)


def rang(hw: str) -> int:
    """Hoe belangrijk is een weg? De belangrijkste weg op een kruispunt loopt door, met zijn strepen."""
    return RANG.get(hw.replace("_link", ""), 0)


def _smooth(a, b, v):
    t = np.clip((np.asarray(v, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def surface_of(t: dict) -> str:
    """Welk soort oppervlak: roads (asfalt), tracks (onverhard) of setts (klinkers, keien)."""
    s, hw = t.get("surface", ""), t.get("highway", "")
    if s in osm3d.PAVED:
        return "roads"
    if s in osm3d.SETTS:
        return "setts"
    if s in osm3d.UNPAVED or (hw in ("track", "path", "bridleway", "footway") and t.get("tracktype") != "grade1"):
        return "tracks"
    return "setts" if hw in ("pedestrian", "steps") else "roads"


def round_corners(P: np.ndarray, w: float) -> np.ndarray:
    """Knikken in de OSM-lijn afronden (kwadratische boog), zodat het lint geen scherpe hoeken heeft."""
    if len(P) < 3:
        return P
    out = [P[0]]
    for a, b, c in zip(P[:-2], P[1:-1], P[2:]):
        u, v = a - b, c - b
        lu, lv = np.hypot(*u), np.hypot(*v)
        if lu < 0.3 or lv < 0.3:
            out.append(b)
            continue
        cos = float(np.dot(u, v) / (lu * lv))  # -1 = rechtdoor
        if cos < -0.985:
            out.append(b)
            continue
        s = min(0.45 * lu, 0.45 * lv, max(3.0, 1.3 * w))
        p0, p1 = b + u / lu * s, b + v / lv * s
        for k in np.linspace(0, 1, 6):
            out.append((1 - k) ** 2 * p0 + 2 * k * (1 - k) * b + k * k * p1)
    out.append(P[-1])
    return np.array(out)


def densify(P: np.ndarray, step: float) -> np.ndarray:
    seg = np.hypot(*np.diff(P, axis=0).T)
    P = P[np.r_[True, seg > 0.05]]
    if len(P) < 2:
        return P
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    q = np.linspace(0, s[-1], max(2, int(np.ceil(s[-1] / step)) + 1))
    return np.stack([np.interp(q, s, P[:, 0]), np.interp(q, s, P[:, 1])], 1)


class SideRoads:
    """rx, rz, ry, rw: route (x, z, hoogte, breedte per punt); tree: KD-boom van de route."""

    def __init__(self, ways, rx, rz, ry, rw, tree, corridor):
        self.ways = ways
        self.kruis = []  # stukken route [van, tot] (punten) waar de strepen van de kruisende weg liggen, niet die van de route
        self.geregeld = []  # kruispunten waar _kruispunt de strepen al heeft gezet
        self.haaientanden = True
        self.route = np.stack([rx, rz], 1)
        self.ry, self.rw, self.tree = ry, rw, tree
        d = np.gradient(self.route, axis=0)
        self.tng = d / np.maximum(1e-6, np.linalg.norm(d, axis=1, keepdims=True))
        self.roads = []
        for pts, t in ways:
            hw = t.get("highway", "")
            if len(pts) < 2 or hw in NOT_BUILT or t.get("tunnel") not in (None, "no"):
                continue
            near = float(tree.query(densify(np.asarray(pts, float), 10.0))[0].min())
            if near > corridor:
                continue
            w, col = osm3d.road_style(t)
            P = densify(round_corners(np.asarray(pts, float), w), 2.5)
            if len(P) >= 2:
                self.roads.append({"P": P, "w": float(w), "col": col, "t": t, "hw": hw, "kind": surface_of(t)})
        self.corridor = corridor
        self.on_route = []  # (routepunt, plek, breedte, richting, hoekstraal) van echte aansluitingen
        self.junctions = []  # (punt op de wegrand, richting van de route af, weg)
        self.drawn = None  # KD-boom van de getekende zijwegen (voor on_road)
        self.drawn_w = np.zeros(0)

    # ---------------------------------------------------------------- terrein
    def level_terrain(self, H, HS, xs, zs, cell, dist, half, skip):
        """Terrein dwars op de zijweg vlak leggen. Zonder dit hangt een weg langs een helling scheef.
        Past H en HS ter plekke aan. Naast de route zelf (berm) en op water (skip) blijft alles zoals het was."""
        pts, ys, ws = [], [], []
        for r in self.roads:
            if r["w"] < 2.4:
                continue
            P = r["P"]
            c = [(P[:, 1] - zs[0]) / cell, (P[:, 0] - xs[0]) / cell]
            y = map_coordinates(HS, c, order=1, mode="nearest")
            pts.append(P)
            ys.append(gaussian_filter1d(y, 3.0, mode="nearest") if len(y) > 4 else y)
            ws.append(np.full(len(P), r["w"] / 2))
        if not pts:
            return 0
        pts, ys, ws = np.concatenate(pts), np.concatenate(ys), np.concatenate(ws)
        cells = np.argwhere(np.isfinite(dist) & ~skip & (dist > half + 7))
        d, i = cKDTree(pts).query(
            np.stack([xs[cells[:, 1]], zs[cells[:, 0]]], 1), distance_upper_bound=float(ws.max()) + 8
        )
        ok = np.isfinite(d)
        cells, d, i = cells[ok], d[ok], i[ok]
        r, c = cells.T
        k = (1 - _smooth(ws[i] + 2.0, ws[i] + 8.0, d)) * _smooth(half[r, c] + 7, half[r, c] + 16, dist[r, c])
        delta = np.clip(ys[i] - HS[r, c], -2.5, 2.5) * k
        H[r, c] += delta
        HS[r, c] += delta
        return int((np.abs(delta) > 0.05).sum())

    # ---------------------------------------------------------------- hulp
    def _edge(self, p):
        """Afstand tot de wegrand van de route (negatief = op de route) en het dichtstbijzijnde routepunt."""
        d, j = self.tree.query(p)
        return d - self.rw[j] / 2, j

    def _y(self, p, lift):
        """Hoogte: op het terrein, en vlak bij de route vloeiend naar het wegdek van de route."""
        p = np.atleast_2d(p)
        e, j = self._edge(p)
        t = _smooth(0.0, 7.0, np.maximum(0, e))
        y0 = self.ry[j] + 0.025 + (lift - LIFT["roads"])
        return y0 + (self.h_at(p[:, 0], p[:, 1]) + lift - y0) * t

    def _visible(self, r):
        """Welke punten van de weg worden getekend? Niet wat op de route ligt, of er als dezelfde weg naast loopt
        (de OSM-as wijkt een paar meter af van het GPS-spoor)."""
        P = r["P"]
        e, j = self._edge(P)
        d = np.gradient(P, axis=0)
        d /= np.maximum(1e-6, np.linalg.norm(d, axis=1, keepdims=True))
        rel, tng = P - self.route[j], self.tng[j]
        # Alleen als het punt echt NAAST de route ligt. Voorbij een keerpunt of het einde van de route ligt de weg in
        # het verlengde: die loopt door (anders valt daar een gat in het asfalt).
        beside = np.abs((rel * tng).sum(1)) < 1.6
        par = np.abs((d * tng).sum(1)) > 0.8
        inside = (e < 0.2) | (par & beside & (e < max(3.5, r["w"] / 2 + 2.0)))
        return inside, e > self.corridor

    def _clip(self, a, b):
        """Snijpunt van lijnstuk a (buiten) - b (binnen) met de wegrand van de route."""
        lo, hi = 0.0, 1.0
        for _ in range(12):
            m = (lo + hi) / 2
            if self._edge(a + (b - a) * m)[0] > 0:
                lo = m
            else:
                hi = m
        return a + (b - a) * hi

    def _runs(self, r):
        P = r["P"]
        inside, far = self._visible(r)
        run = []
        for k in range(len(P)):
            if inside[k] or far[k]:
                if run and inside[k] and not far[k]:
                    self._join(run, run[-1], P[k], r, True)
                if len(run) >= 2:
                    yield np.array(run)
                run = []
                continue
            if not run and k > 0 and inside[k - 1] and not far[k - 1]:
                self._join(run, P[k], P[k - 1], r, False)
            run.append(P[k])
        if len(run) >= 2:
            yield np.array(run)

    def _join(self, run, out, inn, r, end):
        c0 = self._clip(out, inn)
        u = (out - inn) / max(1e-6, np.linalg.norm(out - inn))  # van de route af
        _, j = self._edge(c0)
        if j in (0, len(self.route) - 1) and abs(float(np.dot(u, self.tng[j]))) > 0.8:
            # begin of eind van de route: het lint van de route houdt daar recht op, dus doortrekken tot dat punt
            run.append(self.route[j] - u * 0.4)
            return
        run.append(c0 - u * 0.8)  # 0,8 m onder het asfalt van de route door
        self.junctions.append((c0, u, r))

    # ---------------------------------------------------------------- tekenen
    def _strip(self, kind, L, R, yl, yr, cl, cr, keep=None):
        """Lint tussen twee lijnen L en R (N x 2) met eigen hoogte en kleur per kant."""
        n = len(L)
        A = np.stack([L[:, 0], yl, L[:, 1]], 1)
        B = np.stack([R[:, 0], yr, R[:, 1]], 1)
        cl = np.broadcast_to(cl, (n, 3))
        cr = np.broadcast_to(cr, (n, 3))
        for k in range(n - 1):
            if keep is not None and not (keep[k] and keep[k + 1]):
                continue
            mid = (L[k] + R[k + 1]) / 2
            self.T(*mid)[kind].append(
                (
                    np.array([A[k], B[k], A[k + 1], A[k + 1], B[k], B[k + 1]]),
                    np.array([cl[k], cr[k], cl[k + 1], cl[k + 1], cr[k], cr[k + 1]]),
                )
            )

    def _fan(self, kind, ring, cen, lift, col):
        Q = np.vstack([ring, ring[:1], cen[None]])
        y = self._y(Q, lift)
        V = np.stack([Q[:, 0], y, Q[:, 1]], 1)
        tri = np.concatenate([[V[-1], V[k], V[k + 1]] for k in range(len(ring))])
        self.T(*cen)[kind].append((tri, np.tile(col, (len(tri), 1))))

    def _vlak(self, kind, ring, lift, col):
        """Willekeurige veelhoek vullen (oren afknippen)."""
        import mapbox_earcut as earcut

        idx = earcut.triangulate_float64(ring.astype(np.float64), np.array([len(ring)], np.uint32))
        if not len(idx):
            return
        V = np.stack([ring[:, 0], self._y(ring, lift), ring[:, 1]], 1)[idx].reshape(-1, 3, 3)
        n = np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0])[:, 1]
        V[n < 0] = V[n < 0][:, ::-1]  # bovenkant boven
        tri = V.reshape(-1, 3)
        self.T(*ring.mean(0))[kind].append((tri, np.tile(col, (len(tri), 1))))

    # ---------------------------------------------------------------- kruispunten
    def _armen(self):
        """Kruispunten van straten: {punt: [(richting, breedte, wegsoort, kleur, verhard)]}, met minstens drie armen."""
        bij: dict = {}
        for pts, t in self.ways:
            hw = t.get("highway", "")
            w, col = osm3d.road_style(t)
            straat = hw.replace("_link", "") in (*STREETS, "service", "track")
            if not straat or w < 2.4 or t.get("tunnel") not in (None, "no") or t.get("bridge") not in (None, "no"):
                continue
            P = np.asarray(pts, float)
            for i, p in enumerate(P):
                for stap in (-1, 1):
                    k, af = i, 0.0
                    while 0 <= k + stap < len(P) and af < 11:  # richting over de eerste ± 11 m, niet over één knikje
                        af += float(np.hypot(*(P[k + stap] - P[k])))
                        k += stap
                    if af > 2:
                        d = P[k] - p
                        d /= max(1e-6, np.hypot(*d))
                        sleutel = (round(p[0] * 5), round(p[1] * 5))
                        bij.setdefault(sleutel, (p, []))[1].append((d, float(w), hw, col, surface_of(t) == "roads"))
        return [(p, a) for p, a in bij.values() if len(a) >= 3]

    def _op_route(self, p, d):
        """Punt van een OSM-weg verplaatsen naar de getekende route, als die daar dezelfde kant op loopt (GPS wijkt af)."""
        r, j = self.tree.query(p)
        return self.route[j] if r < 6 and abs(float(self.tng[j] @ d)) > 0.9 else p

    def _kruispunten(self):
        """Op elk kruispunt waar de route niet gewoon rechtdoor over de hoofdweg gaat: de belangrijkste weg krijgt
        doorlopende strepen, ook als de fietser afslaat. De andere armen krijgen haaientanden (of een stopstreep)."""
        n = len(self.route)
        leeg = np.zeros(n, bool)
        for p, armen in self._armen():
            if self.tree.query(p)[0] > 7:
                continue
            # het rechtste, belangrijkste paar armen is de doorgaande weg
            paren = [
                (min(rang(a[2]), rang(b[2])) * 10 - 4 * float(a[0] @ b[0]) + (a[2] == b[2]), x, y)
                for x, a in enumerate(armen)
                for y, b in enumerate(armen)
                if x < y and float(a[0] @ b[0]) < -0.8
            ]
            if not paren:
                continue
            _, x, y = max(paren)
            A, B = armen[x], armen[y]
            zij = [a for k, a in enumerate(armen) if k not in (x, y) and abs(a[0] @ A[0]) < 0.94]
            if not zij or not (A[4] and B[4]) or min(A[1], B[1]) < 3:
                continue
            w = min(A[1], B[1])
            sinus = lambda d: max(0.35, abs(float(d[0] * A[0][1] - d[1] * A[0][0])))
            half = max(a[1] / 2 / sinus(a[0]) for a in zij) + 4.5
            midden = p
            if float(np.abs(self.tng[self.tree.query(p)[1]] @ A[0])) > 0.9:
                midden = self._op_route(p, A[0])
            a, b = self._op_route(p + A[0] * half, A[0]), self._op_route(p + B[0] * half, B[0])
            q = np.linspace(0, 1, max(9, int(half * 2 / 1.0)))[:, None]
            # vloeiend van a via het kruispunt naar b
            as_ = a * (1 - q) ** 2 + 2 * q * (1 - q) * (2 * midden - (a + b) / 2) + b * q**2
            ds = np.gradient(as_, axis=0)
            ds /= np.maximum(1e-6, np.linalg.norm(ds, axis=1, keepdims=True))
            nrm = np.stack([-ds[:, 1], ds[:, 0]], 1)
            # routepunten in dit kruisvlak
            js = np.array(self.tree.query_ball_point(p, half + 6), int)
            v = self.route[js][:, None] - as_[None]
            na = np.hypot(v[..., 0], v[..., 1]).argmin(1)
            langs = np.arange(len(as_))[na]
            opzij = np.abs((v[np.arange(len(js)), na] * nrm[na]).sum(1))
            binnen = (opzij < w / 2 + 0.9) & (langs > 0) & (langs < len(as_) - 1)
            naast = (opzij > w / 2 + 1.0) & (np.hypot(*(self.route[js] - p).T) < 16)
            if not naast.any():
                continue  # de route volgt gewoon de hoofdweg: de strepen van de route kloppen al
            leeg[js[binnen]] = True
            self.geregeld.append(p)
            # asfalt van de hoofdweg eronder door, zodat er nergens gras tussen de linten zit
            lift = LIFT["roads"] - 0.004
            L, R = as_ + nrm * w / 2, as_ - nrm * w / 2
            kleur = np.array(A[3], float)
            self._strip("roads", L, R, self._y(L, lift), self._y(R, lift), kleur, kleur)
            soort = min((A[2], B[2]), key=rang).replace("_link", "")
            s = np.r_[0, np.cumsum(np.hypot(*np.diff(as_, axis=0).T))]
            op = LIFT["roads"] + 0.045  # net boven het wegdek van de route
            i0 = int(np.hypot(*(as_ - midden).T).argmin())

            def streep(off, hw_, keep, s=s, as_=as_, nrm=nrm):
                g, h = as_ + nrm * (off + hw_), as_ + nrm * (off - hw_)
                self._strip("marks", g, h, self._y(g, op), self._y(h, op), WHITE, WHITE, keep)

            if soort in MARKED[:2] or soort == "trunk":
                streep(0.0, 0.06, (s // 3.0).astype(int) % 2 == 0)
            if (soort in MARKED or soort == "unclassified") and w >= 5.5:
                for kant in (1, -1):
                    vrij = np.ones(len(s), bool)
                    for d, bw, *_ in zij:
                        if float(d @ nrm[i0]) * kant > 0:
                            vrij &= np.abs(s - s[i0]) > bw / 2 / sinus(d) + 2.2
                    streep(kant * (w / 2 - 0.285), 0.065, vrij)
            # wie van opzij komt, geeft voorrang
            for d, bw, hw, _, hard in zij:
                if not hard or bw < 4.4 or rang(soort) < 2 or rang(hw) >= rang(soort) + 1:
                    continue
                t = (w / 2 + 0.55) / sinus(d)
                c = self._op_route(p + d * t, d)
                rechts = np.array([d[1], -d[0]])  # rechterhelft voor wie naar het kruispunt toe rijdt
                self._voorrang(c, d, rechts, bw, op)
        i = 0
        while i < n:
            if leeg[i]:
                j = i
                while j + 1 < n and leeg[j + 1]:
                    j += 1
                self.kruis.append((i, j))
                i = j
            i += 1

    def _voorrang(self, c, d, rechts, w, lift):
        """Haaientanden (Nederland) of een onderbroken streep op de rechterhelft van een zijweg. d = van het kruispunt af."""
        breed = w / 2 - 0.45
        if self.haaientanden:
            k = max(2, int(breed / 0.75))
            for u in (np.arange(k) + 0.5) * breed / k + 0.15:
                m = c + rechts * u
                V = np.array([m + rechts * 0.25, m - rechts * 0.25, m + d * 0.62])  # punt naar wie voorrang geeft
                Y = np.stack([V[:, 0], self._y(V, lift), V[:, 1]], 1)
                if np.cross(Y[1] - Y[0], Y[2] - Y[0])[1] < 0:
                    Y = Y[::-1]
                self.T(*m)["marks"].append((Y, np.tile(WHITE, (3, 1))))
            return
        for u in np.arange(0.2, breed, 0.75):
            q = np.array([c + rechts * u, c + rechts * min(breed, u + 0.5)])
            g, h = q + d * 0.3, q
            self._strip("marks", g, h, self._y(g, lift), self._y(h, lift), WHITE, WHITE)

    def draw(self, h_at, T, buildings):
        """Alle zijwegen in de tegels zetten. T(x, z) geeft de tegel; buildings: middelpunten (N x 2)."""
        self.h_at, self.T = h_at, T
        runs = [(k, run) for k, r in enumerate(self.roads) for run in self._runs(r)]
        if not runs:
            return
        # alle getekende punten met richting en breedte: om te weten waar een andere weg kruist
        allp = np.concatenate([p for _, p in runs])
        own = np.concatenate([np.full(len(p), k) for k, p in runs])
        dirs = np.concatenate([np.gradient(p, axis=0) for _, p in runs])
        dirs /= np.maximum(1e-6, np.linalg.norm(dirs, axis=1, keepdims=True))
        hw = np.array([self.roads[k]["w"] / 2 for k in own])
        self.drawn, self.drawn_w = cKDTree(allp), hw
        town = cKDTree(np.asarray(buildings)) if len(buildings) else None
        at = 0
        for k, P in runs:
            self._draw_run(self.roads[k], k, P, dirs[at : at + len(P)], own, dirs, hw, town)
            at += len(P)
        self._kruispunten()
        for c0, u, r in self.junctions:
            self._junction(c0, u, r)

    def _draw_run(self, r, k, P, d, own, dirs, hw, town):
        w, kind, col = r["w"], r["kind"], np.array(r["col"], float)
        lift = LIFT[kind]
        nrm = np.stack([-d[:, 1], d[:, 0]], 1)
        e = self._edge(P)[0]

        def line(off):
            return P + nrm * (np.reshape(off, (-1, 1)) if np.ndim(off) else off)

        if kind == "tracks" and w >= 2.4:
            # karrenspoor: twee sporen, met een begroeide middenstrook en randen
            green = np.array([0.40, 0.44, 0.24])
            offs = [w / 2, w * 0.36, w * 0.13, -w * 0.13, -w * 0.36, -w / 2]
            cols = [green, col, 0.6 * green + 0.4 * col, 0.6 * green + 0.4 * col, col, green]
        else:
            offs, cols = [w / 2, 0.0, -w / 2], [col, col, col]
        lines = [line(o) for o in offs]
        ys = [self._y(q, lift) for q in lines]
        for i in range(len(offs) - 1):
            self._strip(kind, lines[i], lines[i + 1], ys[i], ys[i + 1], cols[i], cols[i + 1])
        # ronde uiteinden: vult de hoek waar twee wegen onder een hoek op elkaar aansluiten
        for q, ee in ((P[0], e[0]), (P[-1], e[-1])):
            if ee > w / 2 + 1:
                a = np.linspace(0, 2 * np.pi, 13)[:-1]
                self._fan(kind, q + np.stack([np.cos(a), np.sin(a)], 1) * w / 2, q, lift - 0.004, col)

        near = e < DETAIL
        if kind != "roads" or w < 3 or not near.any():
            return
        # waar een andere zijweg kruist of aansluit: geen rand, stoep of belijning
        free = e > 4.5
        for i, js in enumerate(self.drawn.query_ball_point(P, w / 2 + float(hw.max()) + 1.2)):
            js = np.array(js)
            js = js[own[js] != k]
            if len(js):
                dd = np.hypot(*(self.drawn.data[js] - P[i]).T)
                cross = np.abs(dirs[js] @ d[i]) < 0.85
                if (cross & (dd < w / 2 + hw[js] + 1.2)).any():
                    free[i] = False
        keep = near & free
        urban = np.zeros(len(P), bool)
        if town is not None and r["hw"] in STREETS:
            urban = np.array([len(x) >= 5 for x in town.query_ball_point(P, 32.0)])
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        for sg in (1, -1):
            inner = line(sg * w / 2)
            yi = self._y(inner, lift)
            # buiten de kom: grindberm met onregelmatige buitenrand die in het gras overgaat
            o = w / 2 + 0.62 + 0.14 * np.sin(s * 0.83 + sg) + 0.16 * np.sin(s * 0.31 + 2 * sg)
            outer = line(sg * o)
            self._strip(
                "shoulders",
                line(sg * (w / 2 - 0.05)),
                outer,
                yi - 0.012,
                self._y(outer, 0.02),
                (0.86, 0.83, 0.76),
                (0.61, 0.70, 0.40),
                keep & ~urban,
            )
            # in de kom: stoep van 1,5 m met een schuin bandje van 9 cm
            if (keep & urban).any():
                a, b, c = inner, line(sg * (w / 2 + 0.12)), line(sg * (w / 2 + 1.5))
                yb = yi + 0.09
                yc = np.maximum(self._y(c, 0.14), yb - 0.15)
                self._strip("pavement", a, b, yi - 0.01, yb, (0.80, 0.80, 0.78), (0.84, 0.84, 0.82), keep & urban)
                self._strip("pavement", b, c, yb, yc, (0.56, 0.55, 0.53), (0.56, 0.55, 0.53), keep & urban)
        # belijning: middenstreep (3 m om 3 m) en kantstrepen op doorgaande wegen
        if r["hw"].replace("_link", "") in MARKED and w >= 5.5:
            dash = np.floor(s / 5.0).astype(int) % 2 == 0
            for off, half_w, k_ in ((0.0, 0.06, keep & dash), (w / 2 - 0.28, 0.06, keep), (-w / 2 + 0.28, 0.06, keep)):
                a, b = line(off + half_w), line(off - half_w)
                self._strip("marks", a, b, self._y(a, lift + 0.012), self._y(b, lift + 0.012), WHITE, WHITE, k_)

    def _junction(self, c0, u, r):
        """Aansluiting op de route: vlak met afgeronde hoeken, en een stopstreep op straten."""
        e, j = self._edge(c0)
        w = r["w"]
        if e > 1.5 or w < 1.5:
            return
        tng = self.tng[j]
        perp = np.array([-u[1], u[0]])
        cos = float(np.dot(tng, perp))
        if abs(cos) < 0.25:
            return  # (bijna) evenwijdig: geen echte kruising
        rad = 3.2 if w >= 4.5 else 2.0 if w >= 2.4 else 0.8  # straal van de hoeken
        n = len(self.tng) - 1
        bocht = self.tng[min(n, j + 8)] - self.tng[max(0, j - 8)]  # wijst naar de binnenkant als de route hier afslaat
        ring = []
        for s in (1, -1):
            # de rand van de zijweg doortrekken tot op de rand van de route: bij een schuine aansluiting ligt de ene hoek
            # meters verder dan de andere (tot en met 15.0 bleef daar een driehoek gras over)
            rand = c0 + perp * s * w / 2
            buiten, binnen = rand + u * (w + 9), rand - u * (w + 9)
            if self._edge(buiten)[0] <= 0 or self._edge(binnen)[0] >= 0:
                corner = rand
            else:
                corner = self._clip(buiten, binnen)
            k = self._edge(corner)[1]
            langs = self.tng[k] * (1.0 if float(np.dot(self.tng[k], perp)) > 0 else -1.0) * s
            onder = self.route[k] - corner
            onder = onder / max(1e-6, np.linalg.norm(onder)) * 0.5
            edge = corner + langs * rad + onder  # op de rand van de route, een halve meter onder het asfalt
            out = corner + u * rad * 1.3  # op de rand van de zijweg
            if np.linalg.norm(bocht) > 0.5 and float(bocht @ perp) * s < 0:  # buitenbocht: daar sluit geen weg aan
                edge = corner + onder
            arc = [(1 - q) ** 2 * edge + 2 * q * (1 - q) * corner + q * q * out for q in np.linspace(0, 1, 6)]
            ring += arc if s == 1 else arc[::-1]
        self._vlak(r["kind"], np.array(ring), LIFT[r["kind"]] + 0.004, np.array(r["col"], float))
        self.on_route.append((int(j), c0, w, u, rad))
        klaar = any(np.hypot(*(c0 - q)) < 16 for q in self.geregeld)
        if r["kind"] == "roads" and w >= 4.5 and r["hw"] in STREETS and not klaar:
            # stopstreep over de helft waar het verkeer naar de route toe rijdt (rechts houden)
            a = np.array([c0 + u * 1.2 + perp * 0.1, c0 + u * 1.5 + perp * 0.1])
            b = a + perp * (w / 2 - 0.35)
            lift = LIFT["roads"] + 0.018
            self._strip("marks", a, b, self._y(a, lift), self._y(b, lift), WHITE, WHITE)

    def road_junctions(self, dist):
        """[afstand langs de route, kant (1 rechts, -1 links), breedte] per aansluiting, voor de speler."""
        out = []
        for j, c, w, _, _ in self.on_route:
            n = np.array([-self.tng[j][1], self.tng[j][0]])
            side = 1 if float(np.dot(n, c - self.route[j])) > 0 else -1
            out.append([round(float(dist[j]), 1), side, round(w, 1)])
        return out

    def on_road(self, x, z, margin):
        """Liggen deze punten op een getekende zijweg (plus marge)?"""
        if self.drawn is None:
            return np.zeros(len(x), bool)
        d, i = self.drawn.query(np.stack([x, z], 1), k=min(4, len(self.drawn_w)))
        d, i = d.reshape(len(x), -1), i.reshape(len(x), -1)
        hit = (d < self.drawn_w[i] + margin).any(1)
        # aansluitvlakken met hun afgeronde hoeken
        p = np.stack([x, z], 1)
        if self.on_route:
            C = np.array([o[1] for o in self.on_route])
            U = np.array([o[3] for o in self.on_route])
            W, rad = np.array([o[2] for o in self.on_route]), np.array([o[4] for o in self.on_route])
            _, js = cKDTree(C).query(p, k=[1, 2] if len(C) > 1 else [1])
            for j in js.T:
                q = p - C[j]
                out = (q * U[j]).sum(1)
                side = np.abs(q[:, 1] * U[j][:, 0] - q[:, 0] * U[j][:, 1])
                hit |= (out > -1) & (out < rad[j] * 1.3 + margin) & (side < W[j] / 2 + rad[j] + margin)
        return hit
