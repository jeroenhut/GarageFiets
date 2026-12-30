"""Straatvlak (15.4): alle verharding naast de route als één aaneengesloten vlak.

Tot en met 15.3 was elke zijweg een los lint dat over of onder de andere linten lag. Op een kruising gaf dat driehoeken
gras, bruine lappen over het asfalt en stoepen dwars over de weg. Hier worden de wegen eerst als vlakken op elkaar gelegd:
de route wint van asfalt, asfalt van klinkers, klinkers van onverhard. Daarna krijgen de hoeken van een kruising een ronding,
en stoep, stoeprand en berm volgen de rand van het geheel. Er ligt dus nooit iets dubbel.

Werkt per tegel van 500 m, met een marge zodat stoepen en rondingen over de tegelgrens doorlopen."""

from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

from .grond import INZET

MARGE = 12.0
STOEP = 1.8  # m
BAND = 0.14  # breedte van de stoeprand
HOOG = 0.12  # stoep boven het wegdek
BERM = 0.55
KADE_LIFT = 0.2  # bovenkant van de kademuur boven de grond
LIFT = {  # hoogte boven de grond (grond.y)
    "berm": 0.015,
    "tracks": 0.085,
    "setts": 0.10,
    "roads": 0.11,
    "kade": 0.10,
    "deksteen": KADE_LIFT,
    "band": 0.11 + HOOG,
    "stoep": 0.11 + HOOG,
}
GRIND, GROEN = np.array([0.86, 0.83, 0.76]), np.array([0.61, 0.70, 0.40])


def veelhoeken(g) -> list:
    """Alle echte vlakken uit een shapely-vorm."""
    if g is None or g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g]
    return [q for d in getattr(g, "geoms", ()) for q in veelhoeken(d)]


def alleen_vlak(g):
    """Zonder losse lijntjes en punten. Die blijven soms over als je vlakken van elkaar aftrekt; zo'n verzameling heeft voor
    shapely geen rand (boundary is None). Een gewoon vlak komt onveranderd terug."""
    from shapely import union_all

    return g if g.geom_type in ("Polygon", "MultiPolygon") else union_all(veelhoeken(g))


def route_vlak(rx, rz, rw):
    """Het wegdek van de route: vierhoeken tussen opeenvolgende punten, met een rondje op elke scherpe knik.
    Niet aan het begin en eind: daar tekent de speler geen rondje, en dan bleef er een gat in de weg."""
    from shapely import buffer, points, polygons, union_all

    P = np.stack([rx, rz], 1)
    d = np.gradient(P, axis=0)
    d /= np.maximum(1e-6, np.linalg.norm(d, axis=1, keepdims=True))
    n = np.stack([-d[:, 1], d[:, 0]], 1) * np.asarray(rw, float)[:, None] / 2
    L, R = P + n, P - n
    q = polygons(np.stack([L[:-1], R[:-1], R[1:], L[1:]], 1))
    goed = np.array([v.is_valid and v.area > 0.01 for v in q])
    s = np.diff(P, axis=0)
    r = np.arctan2(s[:, 1], s[:, 0])
    knik = np.abs((np.diff(r) + np.pi) % (2 * np.pi) - np.pi)
    rond = np.flatnonzero(np.r_[False, knik > 0.12, False] | ~np.r_[goed, True] | ~np.r_[True, goed])
    delen = [*q[goed], *buffer(points(P[rond]), np.asarray(rw, float)[rond] / 2, quad_segs=5)]
    # eerst per groepje, dat scheelt veel tijd
    return union_all([union_all(delen[i : i + 400]) for i in range(0, len(delen), 400)])


def _hap(p, a, b, c, d):
    """Rechthoek uit een vlak. De snelle knipper struikelt soms over een punt precies op de rand; dan de precieze."""
    from shapely import GEOSException, box, clip_by_rect, make_valid

    try:
        q = clip_by_rect(p, a, b, c, d)
        if q.is_valid:
            return q
    except GEOSException:
        pass
    return make_valid(p).intersection(box(a, b, c, d))


def _knip(poly, x0, z0, cel, uit):
    """Vlak in stukjes van één rastercel knippen: dan volgt het de helling, en sluiten buren precies aan."""
    stapel = [poly]
    while stapel:
        p = stapel.pop()
        a, b, c, d = p.bounds
        i0, i1 = int(np.floor((a - x0) / cel + 1e-7)), int(np.ceil((c - x0) / cel - 1e-7))
        j0, j1 = int(np.floor((b - z0) / cel + 1e-7)), int(np.ceil((d - z0) / cel - 1e-7))
        if i1 - i0 <= 1 and j1 - j0 <= 1:
            uit.append(p)
            continue
        if i1 - i0 >= j1 - j0:
            m = x0 + cel * ((i0 + i1) // 2)
            helft = _hap(p, a - 1, b - 1, m, d + 1), _hap(p, m, b - 1, c + 1, d + 1)
        else:
            m = z0 + cel * ((j0 + j1) // 2)
            helft = _hap(p, a - 1, b - 1, c + 1, m), _hap(p, a - 1, m, c + 1, d + 1)
        for h in helft:
            stapel += [q for q in veelhoeken(h) if q.area > 1e-4]


def driehoeken(vlak, x0, z0, cel) -> np.ndarray:
    """(N x 3 x 2) driehoeken van een vlak, geknipt op het raster."""
    import mapbox_earcut as earcut

    stuk: list = []
    for p in veelhoeken(vlak):
        _knip(p, x0, z0, cel, stuk)
    uit = []
    for p in stuk:
        ringen = [np.asarray(p.exterior.coords)[:-1, :2]] + [np.asarray(r.coords)[:-1, :2] for r in p.interiors]
        pts = np.concatenate(ringen)
        if len(pts) == 3:
            uit.append(pts[None])
            continue
        idx = earcut.triangulate_float64(pts, np.cumsum([len(r) for r in ringen]).astype(np.uint32))
        if len(idx):
            uit.append(pts[idx].reshape(-1, 3, 2))
    return np.concatenate(uit) if uit else np.zeros((0, 3, 2))


def hoeken(vlak, p, straal, bereik):
    """De ronding in de hoeken van een kruispunt bij p: alles waar een cirkel met deze straal niet tussen past."""
    from shapely import Point

    schijf = Point(p).buffer(bereik + 2 * straal, quad_segs=8)
    s = vlak.intersection(schijf)
    if s.is_empty:
        return None
    dicht = s.buffer(straal, quad_segs=6).buffer(-straal, quad_segs=6)
    vul = dicht.difference(s).intersection(Point(p).buffer(bereik, quad_segs=8))
    return vul.buffer(0.03) if not vul.is_empty else None


def verdeel(vorm, vakken) -> dict:
    """{sleutel: vorm binnen dat vak} voor {sleutel: (x0, z0, x1, z1)}, door steeds in tweeën te knippen.
    Tot 15.10.3 werd voor elke tegel de hele route afgezocht: twee keer zo lang werd dan vier keer zo traag."""
    from shapely import box

    uit = {}
    stapel = [(vorm, list(vakken.items()))]
    while stapel:
        g, rij = stapel.pop()
        if g is None or g.is_empty:
            continue
        if len(rij) == 1:
            uit[rij[0][0]] = g.intersection(box(*rij[0][1]))
            continue
        b = np.array([v for _, v in rij])
        as_ = int(np.ptp(b[:, 1]) > np.ptp(b[:, 0]))
        rij = [rij[i] for i in np.argsort(b[:, as_], kind="stable")]
        m = len(rij) // 2
        for deel in (rij[:m], rij[m:]):
            b = np.array([v for _, v in deel])
            # een meter ruimer: de echte rand van een vak wordt pas in de laatste stap geknipt
            stapel.append((g.intersection(box(*(b[:, :2].min(0) - 1), *(b[:, 2:].max(0) + 1))), deel))
    return uit


def afstand(P, vlak, grens):
    """Afstand van punten tot een vlak, tot aan `grens`; verder weg is gewoon `grens`. Zoekt per punt alleen de lijnstukken
    in de buurt, in plaats van de hele rand af te gaan."""
    from shapely import STRtree, boundary, contains_xy, get_coordinates, get_parts, linestrings, points, prepare

    delen = [get_coordinates(q) for q in get_parts(get_parts(boundary(vlak)))]
    d = np.full(len(P), float(grens))
    if not delen:
        return d
    lijn = np.concatenate([np.stack([q[:-1], q[1:]], 1) for q in delen])
    i, afst = STRtree(linestrings(lijn)).query_nearest(
        points(P), max_distance=grens, return_distance=True, all_matches=False
    )
    d[i[0]] = np.minimum(afst, grens)
    prepare(vlak)
    d[contains_xy(vlak, P[:, 0], P[:, 1])] = 0.0
    return d


class Straatvlak:
    """wegen: [dict(lijn=(N x 2), w, soort, kleur, straat=bool, kom=[bool per punt], auto=bool)]; route = shapely-vlak."""

    def __init__(self, wegen, route, stoeproute, bermroute, knopen, tegel, raster, nogeens=None, kade=()):
        self.wegen, self.route, self.nogeens = wegen, route, nogeens
        self.stoeproute, self.bermroute = stoeproute, bermroute  # stukken route met een stoep / met een berm
        self.knopen = knopen  # [(punt, straal, bereik)]
        self.tegel, self.raster = tegel, raster
        from shapely import union_all

        self.kade = union_all(list(kade)) if len(kade) else None  # grachten: hier komt een kademuur
        self.dekken = {}  # per tegel: (stukken verharding waar geen gras ligt, stoep)
        from shapely import LineString, STRtree

        self.vlak = []
        for w in wegen:
            v = LineString(w["lijn"]).buffer(w["w"] / 2, quad_segs=5, cap_style="round" if w["w"] > 2 else "flat")
            self.vlak.append(v)
        self.boom = STRtree(self.vlak) if self.vlak else None
        self.per_tegel = {}  # {naam: {tegel: het stuk van de route, stoep, berm of gracht op die tegel}}, zie verdeel_route

    def ruim(self, tx, tz):
        T = self.tegel
        return tx * T - MARGE, tz * T - MARGE, (tx + 1) * T + MARGE, (tz + 1) * T + MARGE

    def verdeel_route(self, tegels):
        """Alles wat zo lang is als de route één keer over de tegels verdelen."""
        vakken = {(tx, tz): self.ruim(tx, tz) for tx, tz in tegels}
        for naam in ("route", "nogeens", "stoeproute", "bermroute", "kade"):
            if getattr(self, naam) is not None:
                self.per_tegel[naam] = verdeel(getattr(self, naam), vakken)

    def _deel(self, naam, tx, tz, ruim):
        if naam in self.per_tegel:
            from shapely import Polygon

            return self.per_tegel[naam].get((tx, tz), Polygon())
        return getattr(self, naam).intersection(ruim)

    def _kom(self, w, kom):
        """Vlak van de stukken van een weg binnen (of buiten) de bebouwde kom."""
        from shapely import LineString, union_all

        k = np.asarray(w["kom"], bool) == kom
        delen, i = [], 0
        while i < len(k):
            if k[i]:
                j = i
                while j + 1 < len(k) and k[j + 1]:
                    j += 1
                if j > i:
                    delen.append(LineString(w["lijn"][i : j + 1]).buffer(w["w"] / 2, quad_segs=5, cap_style="flat"))
                i = j
            i += 1
        return union_all(delen) if delen else None

    def tegel_vlakken(self, tx, tz, eenvoudig=False, net=0.0):
        """{soort: vlak} voor één tegel, plus de stoeprand als lijn. eenvoudig: alleen wegdek, zonder ronding of stoep.
        net: alle hoekpunten eerst op een roostertje van zoveel meter; dat helpt als de meetkunde anders vastloopt."""
        from shapely import box, set_precision, union_all
        from shapely.prepared import prep

        netjes = lambda g: set_precision(g, net) if net else g

        T = self.tegel
        vak = box(tx * T, tz * T, (tx + 1) * T, (tz + 1) * T)
        ruim = vak.buffer(MARGE, join_style="mitre")
        ids = list(self.boom.query(ruim, predicate="intersects")) if self.boom is not None else []
        R = netjes(self._deel("route", tx, tz, ruim))
        per = {"roads": [], "setts": [], "tracks": []}
        straat, buiten = [], []
        for i in ids:
            w = self.wegen[i]
            v = netjes(self.vlak[i].intersection(ruim))
            per[w["soort"]].append(v)
            if w["straat"] and w["soort"] != "tracks":
                s = self._kom(w, True)
                if s is not None:
                    straat.append(s.intersection(ruim))
            if w["auto"] and w["soort"] == "roads":
                b = self._kom(w, False)
                if b is not None:
                    buiten.append(b.intersection(ruim))
        if self.nogeens is not None:
            per["roads"].append(self._deel("nogeens", tx, tz, ruim))
        A = union_all(per["roads"]) if per["roads"] else box(0, 0, 0, 0)
        # hoeken rond maken
        samen = A.union(R)
        extra = []
        for p, straal, bereik in () if eenvoudig else self.knopen:
            if ruim.bounds[0] < p[0] < ruim.bounds[2] and ruim.bounds[1] < p[1] < ruim.bounds[3]:
                h = hoeken(samen, p, straal, bereik)
                if h is not None:
                    extra.append(h)
        if extra:
            A = union_all([A, *extra])
        hard = A.union(R)
        K = union_all(per["setts"]).difference(hard) if per["setts"] else None
        onder = union_all([hard, *([K] if K is not None else [])])
        S = union_all(per["tracks"]).difference(onder) if per["tracks"] else None
        alles = union_all([onder, *([S] if S is not None else [])])
        uit = {"roads": A.difference(R.buffer(-0.12)), "setts": K, "tracks": S}
        if eenvoudig:
            straat, buiten = [], []
        elif self.stoeproute is not None:
            straat.append(self._deel("stoeproute", tx, tz, ruim))
        stoep = None
        if straat:
            stoep = union_all(straat).buffer(STOEP, quad_segs=5).difference(alles)
            stoep = stoep.buffer(-0.3).buffer(0.3, quad_segs=3).difference(alles)  # geen snippers tussen twee wegen
            stoep = alleen_vlak(stoep)
            if not stoep.is_empty:
                band = stoep.intersection(onder.buffer(BAND, quad_segs=3))
                uit["band"], uit["stoep"] = band, stoep.difference(band)
                uit["rand"] = stoep.boundary.intersection(vak)
        if self.bermroute is not None and not eenvoudig:
            buiten.append(self._deel("bermroute", tx, tz, ruim))
        if buiten:
            berm = union_all(buiten).buffer(BERM, quad_segs=3).difference(alles)
            if stoep is not None:
                berm = berm.difference(stoep)
            uit["berm"] = berm
        gracht = self._deel("kade", tx, tz, ruim) if self.kade is not None else None
        if gracht is not None and not gracht.is_empty:
            # langs een gracht ligt tot de rand bestrating, met een deksteen op de muur
            for k in ("tracks", "stoep", "band", "berm"):
                if uit.get(k) is not None:
                    uit[k] = uit[k].difference(gracht)
            steen = gracht.buffer(0.42, join_style="mitre").difference(gracht)
            uit["deksteen"] = steen.difference(hard)
            strook = gracht.buffer(3.2, quad_segs=4).difference(union_all([gracht, steen, alles]))
            for k in ("stoep", "band"):
                if uit.get(k) is not None:
                    uit[k] = uit[k].difference(steen)
                    strook = strook.difference(uit[k])
            # een reepje gras tussen de kade en de straat hoort bij de kade
            vast = [g for g in (strook, alles, uit.get("stoep"), uit.get("band")) if g is not None]
            vol = union_all(vast).buffer(1.3, quad_segs=3).buffer(-1.3, quad_segs=3).intersection(gracht.buffer(9.0))
            strook = union_all([strook, vol.difference(union_all([gracht, steen, *vast[1:]]))])
            uit["kade"] = strook
            if uit.get("berm") is not None:
                uit["berm"] = uit["berm"].difference(union_all([strook, steen]))
        p = prep(vak)
        klaar = {}
        for k, v in uit.items():
            if v is None or v.is_empty:
                continue
            v = v if p.contains(v) else v.intersection(vak)
            if not v.is_empty:
                klaar[k] = v
        klaar["hard"] = onder
        # hieronder ligt geen gras; het gras loopt nog een stukje onder de rand door, dan is er nooit een kier
        dek = [alles, R, *(uit[k] for k in ("band", "stoep", "berm", "kade", "deksteen") if uit.get(k) is not None)]
        if gracht is not None:
            dek.append(gracht)
        klaar["dek"] = union_all(dek).buffer(-INZET, quad_segs=2).intersection(vak.buffer(1.0))
        return klaar

    @staticmethod
    def randlift(P, vlakken):
        """Hoogte van het gras op de rand van de verharding, boven de grond: net onder het vlak dat daar ligt.
        Lag het gras lager (tot en met 15.3 en in de eerste bouw van 15.4 een centimeter of tien), dan keek je van opzij onder
        de weg door en zag je een lichte streep lucht langs elk pad."""
        from shapely import contains_xy, prepare

        lift = np.full(len(P), 0.095)  # de route zelf
        for soort, vlak in vlakken.items():
            prepare(vlak)
            lift[contains_xy(vlak, P[:, 0], P[:, 1])] = LIFT[soort] - 0.015
        return lift


VAST = {
    "stoep": (0.56, 0.55, 0.53),
    "band": (0.84, 0.84, 0.82),
    "kade": (0.62, 0.50, 0.44),
    "deksteen": (0.80, 0.78, 0.73),
}


def teken_tegel(kennis, tx, tz):
    """Eén tegel van teken(). Draait in een hulpproces (ploeg.py), dus zonder iets buiten de tegel te veranderen."""
    from shapely import GEOSException

    sv, wegen_y, kleur = kennis
    x0, z0, cel = sv.raster
    for poging in (dict(), dict(net=0.005), dict(net=0.02), dict(net=0.05), dict(eenvoudig=True, net=0.01)):
        try:
            v = sv.tegel_vlakken(tx, tz, **poging)
            break
        except Exception as e:  # nooit de hele bouw laten stoppen op één kapot stukje kaart
            fout = e
            if not isinstance(e, GEOSException):  # de meetkunde struikelt vaker, iets anders wil ik weten
                print(f"Straatvlak: tegel {tx},{tz} geeft {type(e).__name__}: {e}")
    else:
        raise fout
    if poging.get("eenvoudig"):
        print(f"Straatvlak: tegel {tx},{tz} eenvoudig getekend ({fout})")
    delen = []  # (soort, punten, kleuren)
    stuk: list = []
    for p in veelhoeken(v["dek"]):
        _knip(p, x0, z0, 25.0, stuk)
    dekken = stuk, {k: v[k] for k in LIFT if k in v}
    for soort in ("roads", "setts", "tracks", "stoep", "band", "kade", "deksteen", "berm"):
        if soort not in v:
            continue
        d = driehoeken(v[soort], x0, z0, cel)
        if not len(d):
            continue
        P = d.reshape(-1, 2)
        if soort == "berm":
            af = np.clip(afstand(P, v["hard"], BERM) / BERM, 0, 1)
            y = wegen_y(P, 0.095) * (1 - af) + wegen_y(P, 0.015) * af
            k = np.where(af < 0.5, 0, 1)[:, None]
            c = GRIND * (1 - k) + GROEN * k
        else:
            y = wegen_y(P, LIFT[soort])
            c = np.tile(VAST[soort], (len(P), 1)) if soort in VAST else kleur(P, soort)
        naam = {
            "stoep": "pavement",
            "band": "pavement",
            "berm": "shoulders",
            "kade": "setts",
            "deksteen": "pavement",
        }.get(soort, soort)
        delen.append((naam, np.stack([P[:, 0], y, P[:, 1]], 1), c))
    if "rand" in v:  # stoeprand: rechtopstaand vlakje langs de hele rand
        seg = []
        for lijn in _lijnen(v["rand"]):
            q = np.asarray(lijn.coords)[:, :2]
            for a, b in zip(q[:-1], q[1:]):
                n = max(1, int(np.ceil(np.hypot(*(b - a)) / cel)))
                t = np.linspace(0, 1, n + 1)[:, None]
                r = a + (b - a) * t
                seg.append(np.stack([r[:-1], r[1:]], 1))
        if seg:
            s = np.concatenate(seg)
            y = wegen_y(s.reshape(-1, 2), LIFT["stoep"]).reshape(-1, 2)
            a, b = s[:, 0], s[:, 1]
            A = np.stack([a[:, 0], y[:, 0], a[:, 1]], 1)
            B = np.stack([b[:, 0], y[:, 1], b[:, 1]], 1)
            diep = np.array([0, HOOG + 0.12, 0])
            C, D = B - diep, A - diep
            Q = np.stack([A, B, C, A, C, D, A, C, B, A, D, C], 1).reshape(-1, 3)  # van twee kanten te zien
            delen.append(("randen", Q, np.tile((0.72, 0.72, 0.70), (len(Q), 1))))
    return dekken, delen


def teken(sv: Straatvlak, wegen_y, T, kleur, tegels, ploeg=None):
    """Vlakken naar driehoeken met hoogte en kleur. wegen_y(p, lift) -> hoogte; kleur(p, soort) -> kleur per punt."""
    tegels = [tuple(t) for t in tegels]
    sv.verdeel_route(tegels)
    kennis = sv, wegen_y, kleur
    werk = ploeg.verdeel(teken_tegel, kennis, tegels) if ploeg else (teken_tegel(kennis, *t) for t in tegels)
    aantal = 0
    for (tx, tz), (dekken, delen) in zip(tegels, werk):
        plek = T((tx + 0.5) * sv.tegel, (tz + 0.5) * sv.tegel)
        sv.dekken[tx, tz] = dekken
        for naam, P, c in delen:
            plek[naam].append((P, c))
            aantal += len(P) // 3 if naam != "randen" else 0
    return aantal


def _lijnen(g):
    if g.is_empty:
        return []
    if g.geom_type in ("LineString", "LinearRing"):
        return [g]
    return [q for d in getattr(g, "geoms", ()) for q in _lijnen(d)]


def dichtbij(boom: cKDTree, waarden: np.ndarray, P: np.ndarray) -> np.ndarray:
    return waarden[boom.query(P)[1]]
