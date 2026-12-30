"""Zijwegen: alle OSM-wegen in de corridor behalve de route zelf.

Hier staat welke weg waar loopt, het vlak leggen van het terrein eronder en de belijning. Het oppervlak zelf (asfalt,
klinkers, karrenspoor, stoep en berm als één aaneengesloten vlak) maakt straatvlak.py. Elk soort oppervlak is een eigen mesh
in de tegel (SURFACES), zodat de speler er het juiste materiaal op legt (materialFor in web3d/world3d.js).

De speler maakt van deze meshes ook het masker dat gras en struiken van de zijwegen houdt (web3d/wegmasker.js).
"""

from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter1d, map_coordinates
from scipy.spatial import cKDTree

from . import klok, osm3d, straatvlak, vloeiend
from .bruggen import Bruggen

# meshnamen; 'marks' = belijning, 'shoulders' = grindberm (geen rijvlak)
SURFACES = ("roads", "tracks", "setts", "pavement", "shoulders", "marks", "gazon")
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
    with np.errstate(divide="ignore", invalid="ignore"):  # a == b: dan is het een stap
        t = np.nan_to_num(np.clip((np.asarray(v, float) - a) / (b - a), 0, 1))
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


def ketens(ways) -> list:
    """OSM knipt een straat in stukken. Stukken van dezelfde soort die in elkaars verlengde liggen weer aan elkaar, anders
    zit er op elke knip een knik. ways: [(punten, tags)] -> zelfde vorm."""
    n = len(ways)
    einden: dict = {}
    for i, (P, t) in enumerate(ways):
        if len(P) < 2 or np.allclose(P[0], P[-1]):
            continue
        for kant in (0, 1):
            p, q = (P[0], P[1]) if kant == 0 else (P[-1], P[-2])
            d = q - p
            einden.setdefault((round(p[0] * 5), round(p[1] * 5)), []).append(
                (i, kant, d / max(1e-6, float(np.hypot(*d))), (t.get("highway"), surface_of(t), osm3d.road_style(t)[0]))
            )
    buur: dict = {}
    for lijst in einden.values():
        paren = sorted(
            (float(a[2] @ b[2]), x, y)
            for x, a in enumerate(lijst)
            for y, b in enumerate(lijst)
            if x < y and a[0] != b[0] and a[3] == b[3]
        )
        bezet = set()
        for cos, x, y in paren:
            if cos > -0.75 or x in bezet or y in bezet:
                continue
            bezet |= {x, y}
            a, b = lijst[x], lijst[y]
            buur[a[0], a[1]], buur[b[0], b[1]] = (b[0], b[1]), (a[0], a[1])
    klaar, uit = set(), []
    for i in range(n):
        if i in klaar:
            continue
        # terug tot het begin van de keten, dan vooruit
        k, kant, gezien = i, 0, {i}
        while (k, kant) in buur and buur[k, kant][0] not in gezien:
            k, kant = buur[k, kant]
            kant = 1 - kant
            gezien.add(k)
        stukken = []
        start = k
        while True:
            klaar.add(k)
            P = np.asarray(ways[k][0], float)
            stukken.append(P if kant == 0 else P[::-1])
            volg = buur.get((k, 1 - kant))
            if not volg or volg[0] in klaar:
                break
            k, kant = volg
        uit.append((np.concatenate([stukken[0], *[q[1:] for q in stukken[1:]]]), ways[start][1]))
    return uit


def densify(P: np.ndarray, step: float) -> np.ndarray:
    """Zet punten op een lijn om de `step` meter, en haalt dubbele punten weg."""
    seg = np.hypot(*np.diff(P, axis=0).T)
    P = P[np.r_[True, seg > 0.05]]
    if len(P) < 2:
        return P
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    q = np.linspace(0, s[-1], max(2, int(np.ceil(s[-1] / step)) + 1))
    return np.stack([np.interp(q, s, P[:, 0]), np.interp(q, s, P[:, 1])], 1)


def _tekenen(t: dict) -> bool:
    """Een los getekende stoep of oversteek in OSM slaan we over: de stoep volgt al uit de rand van de straat."""
    return t.get("footway") not in ("sidewalk", "crossing") and t.get("cycleway") != "crossing"


class Hoogte:
    """Hoogte op het terrein of op een brug, los van SideRoads zodat hij naar een hulpproces kan (ploeg.py)."""

    def __init__(self, bruggen, grond):
        self.bruggen, self.grond = bruggen, grond

    def __call__(self, p, lift):
        return self.bruggen.dek(p, self.grond.y(p, lift), lift)


class Kleur:
    """Kleur van het wegdek: van de dichtstbijzijnde weg van die soort, en vlak bij de route die van de route zelf."""

    def __init__(self, weg, boom, rk):
        self.weg, self.boom, self.rk = weg, boom, rk

    def __call__(self, P, soort):
        """Kleur van het wegdek op elk punt. Een karrenspoor is begroeid aan de rand; een zijweg loopt over in de
        kleur van de route."""
        e, j, _ = self.weg.rand(P)
        if soort not in self.boom:
            return self.rk[j]
        boom, kleuren, breedtes = self.boom[soort]
        d, i = boom.query(P)
        c, w = kleuren[i], breedtes[i]
        if soort == "tracks":  # sporen in het midden, begroeid aan de rand
            k = _smooth(0.22 * w, 0.5 * w, d)[:, None] * (w > 2)[:, None]
            return c * (1 - k) + np.array([0.40, 0.44, 0.24]) * k
        if soort == "roads":
            k = _smooth(0.5, 9.0, np.maximum(0, e))[:, None]
            return self.rk[j] * (1 - k) + c * k
        return c


def _kleden(g, *lijst) -> list:
    """Losse vlakken [(rand, kleur, lift)] op de grond `g` leggen -> per vlak (midden, plek, kleur), of None als er niets is."""
    from shapely import Polygon, make_valid

    uit = []
    for rand, kleur, lift in lijst:
        d = straatvlak.driehoeken(make_valid(Polygon(rand)), g.x0, g.z0, g.cel / 3)
        P = d.reshape(-1, 2)
        plek = np.stack([P[:, 0], g.y(P, lift), P[:, 1]], 1) if len(d) else None
        uit.append((P.mean(0), plek, np.tile(kleur, (len(P), 1))) if len(d) else None)
    return uit


class SideRoads:
    """Alle wegen naast de route: hoogte, aansluitingen, kruispunten, strepen, en het terrein eronder vlak gelegd.
    `grond` geeft de hoogte van de grond en de lijn van de route (grond.py)."""

    ploeg = None  # hulpprocessen (ploeg.py), gezet door build_world

    def __init__(self, ways, grond, corridor):
        self.ways = ways
        self.kruis = []  # stukken route [van, tot] (punten) waar de strepen van de kruisende weg liggen, niet die van de route
        self.geregeld = []  # kruispunten waar _kruispunt de strepen al heeft gezet
        self.haaientanden = True
        self.bruggen = Bruggen()  # zie bruggen.py; world.py zet hier die van de kaart
        self.grond, weg = grond, grond.weg
        self.route, self.rw, self.tree, self.tng = weg.P, weg.rw, weg.tree, weg.tng
        self.roads = []
        for pts, t in ketens([(np.asarray(p, float), t) for p, t in ways if _tekenen(t)]):
            hw = t.get("highway", "")
            if len(pts) < 2 or hw in NOT_BUILT or t.get("tunnel") not in (None, "no"):
                continue
            near = float(self.tree.query(densify(np.asarray(pts, float), 10.0))[0].min())
            if near > corridor:
                continue
            w, col = osm3d.road_style(t)
            P = vloeiend.lijn(pts, 2.5, straal=max(3.0, 1.2 * w))
            if len(P) >= 2:
                self.roads.append({"P": P, "w": float(w), "col": col, "t": t, "hw": hw, "kind": surface_of(t)})
        self.corridor = corridor
        self._hoeken = None  # hetzelfde als on_route, klaar om in te zoeken
        self.on_route = []  # (routepunt, plek, breedte, richting, hoekstraal) van echte aansluitingen
        self.junctions = []  # (punt op de wegrand, richting van de route af, weg)
        self.drawn = None  # KD-boom van de getekende zijwegen (voor on_road)
        self.drawn_w = np.zeros(0)

    # ---------------------------------------------------------------- terrein
    def level_terrain(self, H, xs, zs, cell, dist, half, skip):
        """Terrein dwars op de zijweg vlak leggen. Zonder dit hangt een weg langs een helling scheef.
        Past H ter plekke aan. Naast de route zelf (berm) en op water (skip) blijft alles zoals het was."""
        pts, ys, ws = [], [], []
        for r in self.roads:
            if r["w"] < 2.4:
                continue
            P = r["P"]
            c = [(P[:, 1] - zs[0]) / cell, (P[:, 0] - xs[0]) / cell]
            y = map_coordinates(H, c, order=1, mode="nearest")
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
        k = (1 - _smooth(ws[i] + 2.0, ws[i] + 8.0, d)) * _smooth(half[r, c] + 7, half[r, c] + 11, dist[r, c])
        delta = np.clip(ys[i] - H[r, c], -4.0, 4.0) * k
        H[r, c] += delta
        return int((np.abs(delta) > 0.05).sum())

    # ---------------------------------------------------------------- hulp
    def _edge(self, p):
        """Afstand tot de wegrand van de route (negatief = op de route) en het dichtstbijzijnde routepunt."""
        e, j, _ = self.grond.weg.rand(p)
        return (e[0], int(j[0])) if np.ndim(p) == 1 else (e, j)

    def _y(self, p, lift):
        """Hoogte: op het terrein, en vlak bij de route vloeiend naar het wegdek van de route."""
        return self.bruggen.dek(p, self.grond.y(p, lift), lift)

    def _visible(self, r):
        """-> (dezelfde weg als de route, op de route, te ver weg) per punt. De OSM-as wijkt een paar meter af van een
        GPS-spoor; loopt een weg vlak naast de route dezelfde kant op, dan is het de route zelf."""
        P = r["P"]
        e, j = self._edge(P)
        d = np.gradient(P, axis=0)
        d /= np.maximum(1e-6, np.linalg.norm(d, axis=1, keepdims=True))
        rel, tng = P - self.route[j], self.tng[j]
        # Alleen als het punt echt NAAST de route ligt. Voorbij een keerpunt of het einde van de route ligt de weg in
        # het verlengde: die loopt door (anders valt daar een gat in het asfalt).
        beside = np.abs((rel * tng).sum(1)) < 1.6
        par = np.abs((d * tng).sum(1)) > 0.8
        zelfde = par & beside & (e < max(3.5, r["w"] / 2 + 2.0))
        return zelfde, zelfde | (e < 0.2), e > self.corridor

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
        """Stukken van een weg die we tekenen. Ze lopen door tot op de route; het straatvlak knipt daar de overlap weg."""
        P = r["P"]
        zelfde, inside, far = self._visible(r)
        for k in range(1, len(P)):  # aansluitingen op de rand van de route onthouden
            if inside[k] != inside[k - 1] and not far[k] and not far[k - 1]:
                buiten, binnen = (P[k - 1], P[k]) if inside[k] else (P[k], P[k - 1])
                c0 = self._clip(buiten, binnen)
                u = (buiten - binnen) / max(1e-6, float(np.linalg.norm(buiten - binnen)))
                jj = self._edge(c0)[1]
                if not (jj in (0, len(self.route) - 1) and abs(float(u @ self.tng[jj])) > 0.8):
                    self.junctions.append((c0, u, r))
        weg = zelfde | far
        run: list = []
        for k in range(len(P)):
            if not weg[k]:
                if not run and k and zelfde[k - 1]:
                    run += list(P[max(0, k - 3) : k])  # overlap, zodat het vlak aansluit
                run.append(P[k])
                continue
            if run:
                if zelfde[k]:
                    run += list(P[k : k + 3])
                if len(run) >= 2:
                    yield np.array(run)
                run = []
        if len(run) >= 2:
            yield np.array(run)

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

    def kleden(self, lijst):
        """Losse verharde vlakken en gazons (tuinpad, plein voor een winkel) die de grond volgen, verdeeld over de processen.
        lijst: [(soort, omtrek N x 2, kleur, lift)]; ze komen in deze volgorde in de tegels."""
        groepen = [[q[1:] for q in lijst[i : i + 16]] for i in range(0, len(lijst), 16)]
        uit = (
            self.ploeg.verdeel(_kleden, self.grond, groepen)
            if self.ploeg
            else (_kleden(self.grond, *g) for g in groepen)
        )
        for (kind, *_), stuk in zip(lijst, (q for groep in uit for q in groep)):
            if stuk:
                self.T(*stuk[0])[kind].append(stuk[1:])

    # ---------------------------------------------------------------- kruispunten
    def _armen(self, alles=False):
        """Kruispunten van straten: [(punt, [(richting, breedte, wegsoort, kleur, verhard)])], met minstens drie armen.
        alles: ook fiets- en voetpaden meetellen."""
        bij: dict = {}
        for pts, t in self.ways:
            hw = t.get("highway", "")
            w, col = osm3d.road_style(t)
            straat = hw.replace("_link", "") in (*STREETS, "service", "track")
            if (
                (not alles and (not straat or w < 2.4))
                or not _tekenen(t)
                or t.get("tunnel") not in (None, "no")
                or t.get("bridge") not in (None, "no")
            ):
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

    def _knopen(self):
        """Kruispunten met de straal waarmee de hoeken rond worden: [(punt, straal, bereik)]."""
        uit = []
        for p, armen in self._armen(alles=True):
            if self.tree.query(p)[0] > DETAIL:
                continue
            b = sorted((a[1] for a in armen), reverse=True)
            derde = b[2]
            straal = 6.0 if derde >= 4.5 else 3.6 if derde >= 2.8 else 2.0 if derde >= 1.9 else 1.0
            uit.append((p, straal, 0.8 * b[0] + 1.5 * straal + 2))
        return uit

    def draw(self, T, buildings, route=None):
        """Alle zijwegen in de tegels zetten. T(x, z) geeft de tegel; buildings: middelpunten (N x 2).
        route: dict(kleur=(n x 3), stoep=[bool per punt], berm=[bool per punt], raster=(x0, z0, cel), tegel=m)."""
        self.T = T
        self.bruggen.vast(lambda P: self.grond.y(P, 0.0))
        runs = [(k, run) for k, r in enumerate(self.roads) for run in self._runs(r)]
        town = cKDTree(np.asarray(buildings)) if len(buildings) else None
        kom = []
        for k, P in runs:
            u = np.zeros(len(P), bool)
            if town is not None and self.roads[k]["hw"] in STREETS:
                u = np.array([len(x) >= 5 for x in town.query_ball_point(P, 32.0)])
                u = gaussian_filter1d(u.astype(float), 4.0, mode="nearest") > 0.5  # geen stoep van drie meter lang
            kom.append(u)
        if runs:
            # alle getekende punten met richting en breedte: om te weten waar een andere weg kruist
            allp = np.concatenate([p for _, p in runs])
            own = np.concatenate([np.full(len(p), k) for k, p in runs])
            dirs = np.concatenate([np.gradient(p, axis=0) for _, p in runs])
            dirs /= np.maximum(1e-6, np.linalg.norm(dirs, axis=1, keepdims=True))
            hw = np.array([self.roads[k]["w"] / 2 for k in own])
            self.drawn, self.drawn_w = cKDTree(allp), hw
        self._oppervlak(runs, kom, route)
        at = 0
        for (k, P), u in zip(runs, kom):
            self._strepen(self.roads[k], k, P, dirs[at : at + len(P)], own, dirs, hw)
            at += len(P)
        self._kruispunten()
        for c0, u, r in self.junctions:
            self._junction(c0, u, r)

    def _oppervlak(self, runs, kom, route):
        """Het straatvlak (straatvlak.py) maken en in de tegels zetten."""
        rx, rz = self.route.T
        n = len(rx)
        route = route or {}
        raster, tegel = route.get("raster", (0.0, 0.0, 5.0)), route.get("tegel", 500.0)

        def stuk(masker):
            """Vlak van de routepunten waar masker aan staat."""
            m = np.asarray(masker, bool)
            delen, i = [], 0
            while i < n:
                j = i
                while j + 1 < n and m[j + 1] == m[i]:
                    j += 1
                if m[i] and j - i >= 2:
                    delen.append(straatvlak.route_vlak(rx[i : j + 1], rz[i : j + 1], self.rw[i : j + 1]))
                i = j + 1
            from shapely import union_all

            return union_all(delen) if delen else None

        # Waar de route voor de tweede keer over dezelfde weg gaat, tekent de speler haar niet nog eens. Bij een kruispunt ligt
        # die tweede keer soms een halve meter anders; wat daar buiten de eerste keer valt, tekenen we hier.
        dubbel = np.asarray(route["dubbel"], bool) if "dubbel" in route else np.zeros(n, bool)
        R = straatvlak.route_vlak(rx, rz, self.rw) if not dubbel.any() else stuk(~dubbel | np.roll(~dubbel, 1))
        nogeens = stuk(dubbel) if dubbel.any() else None

        wegen = [
            dict(
                lijn=P,
                w=self.roads[k]["w"],
                soort=self.roads[k]["kind"],
                straat=self.roads[k]["hw"] in STREETS,
                auto=self.roads[k]["w"] >= 3,
                kom=u,
            )
            for (k, P), u in zip(runs, kom)
        ]
        sv = straatvlak.Straatvlak(
            wegen,
            R,
            stuk(route["stoep"]) if "stoep" in route else None,
            stuk(route["berm"]) if "berm" in route else None,
            self._knopen(),
            tegel,
            raster,
            nogeens,
            route.get("kade", ()),
        )
        # kleur: van de dichtstbijzijnde weg van die soort, en vlak bij de route die van de route zelf
        boom = {}
        for soort in ("roads", "setts", "tracks"):
            q = [(P, self.roads[k]) for k, P in runs if self.roads[k]["kind"] == soort]
            if q:
                boom[soort] = (
                    cKDTree(np.concatenate([P for P, _ in q])),
                    np.concatenate([np.tile(np.array(r["col"], float), (len(P), 1)) for P, r in q]),
                    np.concatenate([np.full(len(P), r["w"]) for P, r in q]),
                )
        rk = np.asarray(route["kleur"], float) if "kleur" in route else np.tile((0.26, 0.27, 0.29), (n, 1))

        alle = np.concatenate([self.route, *[P for _, P in runs]])
        rand = np.concatenate([alle + [a, b] for a in (-8, 8) for b in (-8, 8)])
        tegels = np.unique(np.floor(rand / tegel).astype(int), axis=0)
        self.vlak = sv
        with klok.deel(klok.WEGEN):
            self.driehoeken = straatvlak.teken(
                sv,
                Hoogte(self.bruggen, self.grond),
                self.T,
                Kleur(self.grond.weg, boom, rk),
                tegels.tolist(),
                self.ploeg,
            )

    def dek(self, tegel):
        """Alles wat op deze tegel verhard is, als losse stukken, en als vlak per soort (voor de hoogte van het gras op de rand)."""
        return self.vlak.dekken.get(tegel, ([], {}))

    def _strepen(self, r, k, P, d, own, dirs, hw):
        """Belijning van een zijweg: middenstreep (3 m om 3 m) en kantstrepen op doorgaande wegen."""
        w = r["w"]
        e = self._edge(P)[0]
        near = e < DETAIL
        if r["kind"] != "roads" or r["hw"].replace("_link", "") not in MARKED or w < 5.5 or not near.any():
            return
        nrm = np.stack([-d[:, 1], d[:, 0]], 1)
        # waar een andere zijweg kruist of aansluit: geen belijning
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
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        dash = np.floor(s / 5.0).astype(int) % 2 == 0
        lift = LIFT["roads"] + 0.014
        for off, half_w, k_ in ((0.0, 0.06, keep & dash), (w / 2 - 0.28, 0.06, keep), (-w / 2 + 0.28, 0.06, keep)):
            a, b = P + nrm * (off + half_w), P + nrm * (off - half_w)
            self._strip("marks", a, b, self._y(a, lift), self._y(b, lift), WHITE, WHITE, k_)

    def _junction(self, c0, u, r):
        """Aansluiting op de route onthouden (voor strepen en begroeiing), en een stopstreep op straten."""
        e, j = self._edge(c0)
        w = r["w"]
        if e > 1.5 or w < 1.5:
            return
        perp = np.array([-u[1], u[0]])
        if abs(float(self.tng[j] @ perp)) < 0.25:
            return  # (bijna) evenwijdig: geen echte kruising
        rad = 6.0 if w >= 4.5 else 3.6 if w >= 2.8 else 1.5  # ongeveer de straal van de hoeken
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

    def verkeer(self, dist, soort):
        """Armen waar auto's vandaan kunnen komen of heen kunnen rijden (web3d/verkeer.js). soort: wegsoort per routepunt.
        [{d, k (1 rechts, -1 links), w, s (wegsoort), v, p: [[x, y, z], ...] van de route af, ongeveer om de 5 m}]
        v: 'zij' = de arm geeft voorrang aan de route, 'hoofd' = andersom, 'gelijk' = rechts gaat voor."""
        uit = []
        for c0, u, r in self.junctions:
            e, j = self._edge(c0)
            w, hw, t = r["w"], r["hw"].replace("_link", ""), self.tng[j]
            if (
                e > 1.5
                or w < 3
                or r["kind"] == "tracks"
                or hw not in (*STREETS, "service")
                or r["t"].get("access") in ("no", "private")
            ):
                continue
            if abs(float(t[0] * u[1] - t[1] * u[0])) < 0.35:
                continue
            P = r["P"]
            i = int(np.hypot(*(P - c0).T).argmin())
            stap = (
                1 if i + 1 < len(P) and (i == 0 or float((P[i + 1] - P[i]) @ u) > float((P[i - 1] - P[i]) @ u)) else -1
            )
            lijn, k, s = [c0], i, 0.0
            while 0 <= k < len(P) and s < 90:
                q = P[k]
                if float((q - c0) @ u) > 1.0 or len(lijn) > 1:
                    if len(lijn) > 1 and self._edge(q)[0] < 0.5:
                        break  # de weg komt weer op de route uit
                    s += float(np.hypot(*(q - lijn[-1])))
                    lijn.append(q)
                k += stap
            if s < 28:
                continue
            q = densify(np.array(lijn), 5.0)
            y = self._y(q, LIFT["roads"])
            n = np.array([-t[1], t[0]])
            a, b = rang(soort[j]), rang(hw)
            regel = (
                "zij"
                if hw in ("service", "living_street") or (a > b and a >= 2)
                else "hoofd"
                if b > a and b >= 2
                else "gelijk"
            )
            uit.append({"d": round(float(dist[j]), 1), "k": 1 if float(n @ (c0 - self.route[j])) > 0 else -1, "w": round(w, 1), "s": hw, "v": regel,
                        "p": [[round(float(v), 2) for v in (x, h, z)] for (x, z), h in zip(q, y)]})  # fmt: skip
        return sorted(uit, key=lambda a: a["d"])

    def on_road(self, x, z, margin):
        """Liggen deze punten op een getekende zijweg (plus marge, één getal of per punt)?"""
        if self.drawn is None:
            return np.zeros(len(x), bool)
        d, i = self.drawn.query(np.stack([x, z], 1), k=min(4, len(self.drawn_w)))
        d, i = d.reshape(len(x), -1), i.reshape(len(x), -1)
        margin = np.broadcast_to(np.asarray(margin, float), len(x))
        hit = (d < self.drawn_w[i] + margin[:, None]).any(1)
        # aansluitvlakken met hun afgeronde hoeken
        p = np.stack([x, z], 1)
        if self.on_route:
            if self._hoeken is None or len(self._hoeken[0]) != len(self.on_route):  # dit wordt duizenden keren gevraagd
                C, W, U, rad = (np.array([o[i] for o in self.on_route]) for i in (1, 2, 3, 4))
                self._hoeken = C, W, U, rad, cKDTree(C)
            C, W, U, rad, boom = self._hoeken
            _, js = boom.query(p, k=[1, 2] if len(C) > 1 else [1])
            for j in js.T:
                q = p - C[j]
                out = (q * U[j]).sum(1)
                side = np.abs(q[:, 1] * U[j][:, 0] - q[:, 0] * U[j][:, 1])
                hit |= (out > -1) & (out < rad[j] * 1.3 + margin) & (side < W[j] / 2 + rad[j] + margin)
        return hit
