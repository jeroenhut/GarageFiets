"""Kappen voor onbemeten gebouwen. Knip elk dakvlak af op de werkelijke omtrek,
zodat boven een binnenhoek geen dak zweeft. Voor gemeten daken blijft dakvorm.py leidend.
"""

import math

import mapbox_earcut as earcut
import numpy as np
from shapely import Polygon, Point, GEOSException

from . import pandvorm
from .bouwboek import GEBED, BEDRIJF
from .gevels import OP, STEEN, HOUT, GLAS, DONKER, WIT, BRONS, Vlak, drie


def profielen(dak, w, l):
    """Convexe dakvlakken in lokale x,z met relatieve hoogte 0..1. w en l zijn halve maten."""
    if dak in ('schild', 'piramide', 'wolf', 'mansarde'):
        s = min(w * 0.93, l * 0.72)
        nok = 0 if dak == 'piramide' else l - s
        ringen = [(w, l, 0)]
        if dak == 'wolf':
            ringen.append((w * 0.4, l, 0.6))
            nok = l - 0.45 * s
        elif dak == 'mansarde':
            ringen.append((0.78 * w, l - 0.22 * s, 0.7))
        ringen.append((0, nok, 1.0))

        def ring(x, z, y):
            return [(x, z, y), (-x, z, y), (-x, -z, y), (x, -z, y)]

        vorige = ring(*ringen[0])
        for r in ringen[1:]:
            boven = ring(*r)
            for i in range(4):
                if r[1] == l and i % 2 == 0:
                    continue
                vlak = [vorige[i], vorige[(i + 1) % 4], boven[(i + 1) % 4], boven[i]]
                yield list(dict.fromkeys(vlak))
            vorige = boven
        return
    if dak == 'boog':
        lijn = [(math.cos(i * math.pi / 10), math.sin(i * math.pi / 10)) for i in range(10, -1, -1)]
    else:
        lijn = {
            'plat': [(-1, 0), (1, 0)],
            'gebroken': [(-1, 0), (-0.65, 0.72), (0, 1), (0.65, 0.72), (1, 0)],
            'lessenaar': [(-1, 0), (1, 1)],
            'asym': [(-1, 0), (-0.34, 1), (1, 0)],
            'dubbel': [(-1, 0), (-0.5, 1), (0, 0), (0.5, 1), (1, 0)],
            'zaag': [(-1, 0), (-0.52, 1), (-0.333, 0), (0.146, 1), (0.333, 0), (0.812, 1), (1, 0)],
            'afgeknot': [(-1, 0), (-0.49, 1), (0.49, 1), (1, 0)],
            'monitor': [(-1, 0), (-0.27, 0.41), (-0.24, 0.79), (0, 1), (0.24, 0.79), (0.27, 0.41), (1, 0)],
            'vlinder': [(-1, 1), (0, 0), (1, 1)],
        }.get(dak, [(-1, 0), (0, 1), (1, 0)])
    for (a, y), (b, h) in zip(lijn, lijn[1:]):
        yield [(a * w, -l, y), (b * w, -l, h), (b * w, l, h), (a * w, l, y)]


def vlakken(dak, w, l, omtrek, eenvoudig):
    """De dakvlakken van een kap, bijgesneden op de echte omtrek van het gebouw."""
    for vlak in profielen(dak, w, l):
        q = np.array(vlak, float)
        if eenvoudig:
            yield q
            continue
        p = Polygon(q[:, :2])
        if p.area < 0.00001:
            continue
        a, b, c = np.linalg.solve(np.column_stack((q[:3, :2], np.ones(3))), q[:3, 2])
        snede = omtrek.intersection(p)
        for g in getattr(snede, 'geoms', [snede]):
            if g.geom_type == 'Polygon' and g.area > 0.000001:
                # Een hof dat volledig in één dakvlak ligt, blijft een uitsparing.
                delen = pandvorm.driehoeken(g) if len(g.interiors) else [np.array(g.exterior.coords)[:-1]]
                for xz in delen:
                    yield np.column_stack((xz, xz @ [a, b] + c))


def topgevel(v, w, h, st, stijl):
    """De punt van een gevel boven de goot: trapgevel, halsgevel of gewoon met een lijst."""
    trim = st['trim']
    if stijl in ('trap', 'hals'):
        stappen = 5 if stijl == 'trap' else 3
        for k in range(stappen):
            b = w * (1 - (k / stappen) ** (0.71 if stijl == 'hals' else 1))
            z = k * h / stappen
            y = h / stappen + 0.28
            v.blok(0, z, b, y, 0.23, st['tint'], -0.1, st['wall'], True)
            v.blok(0, z + y, b + 0.15, 0.125, 0.32, STEEN, -0.15, rondom=True)
        if stijl == 'hals':
            v.schijf(0, h + 0.25, min(0.48, w * 0.093), 0.201, STEEN)
    if stijl == 'hijs':
        v.blok(0, h * 0.79, 0.165, 0.19, 1.06, HOUT, 0, rondom=True)
        v.blok(0, h * 0.79 - 0.28, 0.047, 0.29, 0.052, DONKER, 0.96, rondom=True)
    if stijl == 'vakwerk':
        v.blok(0, -0.015, 0.15, h, 0.126, HOUT)
        for s in (-1, 1):
            v.streep(0, h - 0.14, s * w * 0.47, 0.019, 0.082, 0.135, HOUT)
            v.streep(s * w * 0.2, 0.04, s * w * 0.2, h * 0.54, 0.082, 0.112, HOUT)
    if h > 1.64 and w > 3:
        n = 2 if w >= 9 and h >= 2.74 and stijl != 'hijs' else 1
        for i in range(n):
            x = (i - (n - 1) * 0.5) * min(2.16, w * 0.235)
            if stijl == 'vakwerk':
                x = math.copysign(0.097 * w, x)
            r = min(0.95, w * 0.125)
            hoogte = min(1.25, h * 0.5)
            v.blok(x, 0.27, r + 0.18, hoogte + 0.17, 0.26, trim, -0.005, rondom=True)
            v.plaat(x, 0.35, r, hoogte, 0.268, GLAS, 'glass')
            v.plaat(x, 0.35, 0.052, hoogte, 0.273, trim)
            v.plaat(x, 0.35 + hoogte * 0.63, r, 0.048, 0.278, trim)
            v.blok(x, 0.23, r + 0.28, 0.08, 0.28, STEEN)


def opbouw(v, w, l, st, kleur):
    """Dakobjecten in dezelfde assen als de kap, uitsluitend op eenvoudige grondvormen."""
    p = st['plan']
    h = p.stijging
    if p.dak == 'plat':
        if w > 3 and l > 3 and p.ontwerp.gebruik not in ('garage', 'schuur'):
            for i in range(min(4, max(1, int(l / 5)))):
                z = (i + 0.5) * 3.0 - l * 0.67
                v.blok(-w * 0.26, 0, 1.67, 0.43, 1.27, STEEN, z, 'metal', True)
                v.blok(-w * 0.26, 0.43, 1.71, 0.077, 1.34, DONKER, z - 0.035, 'metal', True)
        return
    if p.ontwerp.gebruik in BEDRIJF or w < 1.6 or l < 1.8:
        return
    schoorsteen = not p.hoogte and (p.jaar < 1985 or p.zaad % 4 == 0)
    if schoorsteen and p.dak in ('zadel', 'gebroken', 'schild', 'wolf', 'mansarde', 'piramide'):
        z = min(l * 0.51, max(0.0, l - w - 0.55)) if p.dak != 'piramide' else 0
        if p.zaad % 2:
            z = -z
        v.blok(0.26, max(0, h - 2), 0.59, min(h, 2) + 0.84, 0.62, st['tint'], z - 0.31, st['wall'], True)
        v.blok(0.26, h + 0.84, 0.74, 0.116, 0.75, STEEN, z - 0.375, rondom=True)
        for s in (-1, 1):
            v.blok(0.26 + s * 0.158, h + 0.95, 0.185, 0.25, 0.19, HOUT, z - 0.095, rondom=True)
        v.o.rook.append([round(float(x), 2) for x in v.p(0.26, h + 1.2, z)])
    if p.dak in ('mansarde', 'gebroken') and h > 2.8 and min(w, l) > 2.24:
        # Kleine stenen dakkapellen in het onderste, steile vlak. Bij een mansarde ook op de kopse kanten.
        zijden = [(v.t, -v.n, w, l), (-v.t, v.n, w, l)]
        if p.dak == 'mansarde':
            zijden.extend([(v.n, v.t, l, w), (-v.n, -v.t, l, w)])
        for n, t, r, breedte in zijden:
            aantal = max(1, min(6, int((breedte * 2 - 1.55) / 3.15)))
            for k in range(aantal):
                x = (k - (aantal - 1) / 2) * 3.15
                lengte = (
                    0.22 * min(w * 0.93, l * 0.72)
                    if p.dak == 'mansarde' and r == l
                    else (0.35 if p.dak == 'gebroken' else 0.22) * w
                )
                diep = lengte * 0.92
                g = Vlak(v.o, v.a + n * (r - 0.04 * lengte) + t * x + OP * 0.19 * h, t, n)
                g.blok(0, -0.32, 1.33, 1.61, diep, STEEN, -diep, rondom=True)
                g.blok(0, 1.26, 1.51, 0.125, diep + 0.14, DONKER, -diep, rondom=True)
                g.plaat(0, 0.01, 1.04, 1.13, 0.018, GLAS, 'glass')
                g.plaat(0, 0.01, 0.062, 1.15, 0.036, WIT)
                g.plaat(0, 0.73, 1.06, 0.049, 0.048, WIT)
        return
    if p.dak not in ('zadel', 'schild', 'wolf') or l < 2.8 or h < 1.75 or w < 2.4:
        return
    # Bouwwerkjes op het dak gaan aan beide kanten even diep het dakvlak in.
    vrij = l - (min(w * 0.93, l * 0.72) if p.dak == 'schild' else 0.45 * w if p.dak == 'wolf' else 0)
    if vrij < 1.33:
        return
    extra = st.get('afwerking', {}).get('kap')
    if extra == 'dakramen':
        for z in (-vrij * 0.5, vrij * 0.5):

            def punt(u, r):
                return v.p(w * u, h * (1 - u) + 0.069, z + r)

            v.o.quad('metal', punt(0.75, 0.51), punt(0.75, -0.51), punt(0.41, -0.51), punt(0.41, 0.51), DONKER)

            def glas(u, r):
                return punt(u, r) + OP * 0.032

            v.o.quad('glass', glas(0.73, 0.45), glas(0.73, -0.45), glas(0.43, -0.45), glas(0.43, 0.45), GLAS)
        return
    if extra != 'panelen' and p.jaar < 1995 and (p.breed or p.zaad % 3 == 0) and h > 2.65:
        for s in (-1, 1):
            t, n = -s * v.n, s * v.t
            aantal = min(3, max(1, int(vrij / 3.3)))
            for k in range(aantal):
                x = (k - (aantal - 1) * 0.5) * 3.15
                bodem = h * 0.26
                voor = v.p(s * w * 0.76, bodem, 0) + t * x
                g = Vlak(v.o, voor, t, n)
                diepte = w * (1.34 / h + 0.086)
                g.blok(0, -0.19, 1.79, 1.4, diepte, st['trim'], -diepte, rondom=True)
                g.blok(0, 1.21, 2.01, 0.135, diepte + 0.14, DONKER, -diepte, rondom=True)
                g.plaat(0, 0.01, 1.53, 0.99, 0.016, GLAS, 'glass')
                g.plaat(0, 0.01, 0.067, 0.99, 0.023, st['trim'])
    elif (p.jaar >= 1995 and extra != 'zonder_panelen') or extra == 'panelen':
        for k in range(min(5, int(vrij))):
            z = -min(5, int(vrij)) * 0.565 + 1.13 * k

            def paneel(u, d):
                return v.p(w * u, (1 - u) * h + 0.067, z + d)

            v.o.quad(
                'glass', paneel(0.8, 1.08), paneel(0.8, 0), paneel(0.24, 0), paneel(0.24, 1.08), [0.038, 0.069, 0.113]
            )


def dak(out, P, box, top, st, kleur, dicht, straat=None, dwars=None, hoven=(), richting=None):
    """Teken de kap en sluit elke gevel tot de daklijn. Retourneert het lokale assenstelsel voor de kerktoren."""
    p = st['plan']
    t = box[1] - box[0]
    t = t / max(1e-8, np.linalg.norm(t))
    n = np.array([-t[1], t[0]])
    overdwars = (
        p.vast and p.jaar >= 1920 and p.ontwerp.gebruik == 'rij' and straat is not None and abs(n @ straat) > 0.7
    )
    kopgevel = p.ontwerp.gevel in ('trap', 'hals', 'hijs') and straat is not None and abs(n @ straat) < 0.7
    if dwars or (dwars is None and (overdwars or kopgevel)):
        t, n = n, -t
    if straat is not None and n @ straat < 0:
        t, n = -t, -n
    if richting is not None:
        hoek = math.radians(richting)
        t = np.array([-math.sin(hoek), math.cos(hoek)])
        n = np.array([-t[1], t[0]])
    # De minimale rechthoek bepaalt alleen de oriëntatie. Herbereken het midden
    # uit de oorspronkelijke punten in dubbele precisie, ook ver van de routeoorsprong.
    x, z = P @ t, P @ n
    c = t * ((x.max() + x.min()) * 0.5) + n * ((z.max() + z.min()) * 0.5)
    lokaal = np.column_stack(((P - c) @ t, (P - c) @ n))
    w, l = np.max(abs(lokaal), axis=0)
    v = Vlak(out, drie(c) + OP * top, drie(t), drie(n))
    binnen = [np.column_stack(((ring - c) @ t, (ring - c) @ n)) for ring in hoven]
    poly = Polygon(lokaal, binnen)
    if not poly.is_valid:
        poly = poly.buffer(0)
    eenvoudig = not binnen and len(P) == 4 and poly.area >= 3.9999999 * w * l
    recht = not binnen and len(P) == 4 and poly.area >= 3.996 * w * l and richting is None
    h = p.stijging
    rand = poly.boundary
    try:
        stukken = list(vlakken(p.dak, w, l, poly, eenvoudig))
    except (GEOSException, np.linalg.LinAlgError):
        stukken = []
    if not stukken:
        return None
    # De theoretische piramidetop kan in een hof of een uitsparing vallen.
    # Laat het hoogste resterende punt samenvallen met de opgegeven nok.
    factor = max(float(q[:, 2].max()) for q in stukken)
    if factor > 1e-8 and (p.hoogte or st.get('kapmaat')) and factor < 1 - 1e-8:
        h /= factor
    for q in stukken:
        q[:, 2] *= h
        xz = q[:, :2]
        # Tegen de klok in op de kaart. Van boven gezien is de volgorde omgekeerd (Y is omhoog).
        if xz[:, 0] @ np.roll(xz[:, 1], -1) < xz[:, 1] @ np.roll(xz[:, 0], -1):
            q = q[::-1]
            xz = q[:, :2]
        pos = v.a + q[:, 0:1] * v.t + q[:, 1:2] * v.n + q[:, 2:3] * OP
        tri = earcut.triangulate_float64(np.ascontiguousarray(xz), np.array([len(q)], np.uint32)).reshape(-1, 3)[
            :, ::-1
        ]
        if not len(tri):
            continue
        u, r, s = pos[tri[0]]
        norm = np.cross(r - u, s - u)
        as_u = np.cross(norm, OP)
        if np.linalg.norm(as_u) < 1.0e-7:
            as_u = v.t
        as_u = as_u / np.linalg.norm(as_u)
        as_v = np.cross(norm, as_u) / max(1.0e-9, np.linalg.norm(norm))
        uv = np.column_stack(((pos - u) @ as_u, (pos - u) @ as_v))
        mat = st['roof']
        if p.dak in ('zaag', 'monitor') and abs(norm[1]) < 0.7 * np.linalg.norm(norm):
            mat = 'glass'
        out.tri(mat, list(pos[tri.ravel()]), list(uv[tri.ravel()]), GLAS if mat == 'glass' else kleur)
        for i in range(len(q)):
            a, b = q[i - 1], q[i]
            midden = (a + b) * 0.5
            if eenvoudig:
                buiten = abs(abs(midden[0]) - w) < 0.00001 or abs(abs(midden[1]) - l) < 0.00001
            else:
                buiten = rand.distance(Point(*midden[:2])) < 0.001
            if not buiten:
                continue
            lengte = np.linalg.norm(a[:2] - b[:2])
            if lengte < 0.002:
                continue
            A, B = pos[i - 1], pos[i]
            if max(a[2], b[2]) > 0.002:
                uit = [B - OP * b[2], A - OP * a[2], A, B]
                materiaal, tint = ('eu_lariks', np.ones(3) * 0.84) if st['wood_top'] else (st['wall'], st['tint'])
                out.quad(materiaal, *uit, tint, [(0, 0), (lengte, 0), (lengte, a[2]), (0, b[2])])
            if dicht:
                u = (A - B + OP * (b[2] - a[2])) / lengte
                normaal = np.cross(u, OP)
                breed = 0.025 if p.vast else 0.41 if st['zone'] == 'alpen' else 0.161
                buiten_a, buiten_b = A + normaal * breed, B + normaal * breed
                out.quad(
                    'trim',
                    buiten_b - OP * 0.15,
                    buiten_a - OP * 0.15,
                    buiten_a + OP * 0.035,
                    buiten_b + OP * 0.035,
                    st['trim'],
                )
                out.quad(mat, A, B, buiten_b, buiten_a, kleur)
                out.quad(
                    'trim', A - OP * 0.15, buiten_a - OP * 0.15, buiten_b - OP * 0.15, B - OP * 0.15, st['trim'] * 0.66
                )
                if p.dak == 'plat' and not p.hoogte:
                    out.box(
                        'metal',
                        (A + B) * 0.5 + OP * 0.058 - normaal * 0.077,
                        u,
                        normaal,
                        lengte,
                        0.174,
                        0.165,
                        DONKER,
                        True,
                    )
    if dicht and recht and p.ontwerp.gebruik not in GEBED:
        if p.dak in ('zadel', 'gebroken', 'wolf') and h > 1.2 and p.ontwerp.gebruik not in BEDRIJF:
            for s in (-1, 1):
                g = Vlak(out, v.p(0, 0, l * s), v.t * s, v.n * s)
                stijl = p.ontwerp.gevel if s == 1 else ''
                topgevel(g.deel("topgevel"), 2 * w, h * (0.58 if p.dak == 'wolf' else 1), st, stijl)
        if not p.hoogte or st.get("afwerking", {}).get("kap") == "panelen":
            opbouw(v.deel("opbouw"), w, l, st, kleur)
    return v, poly, w, l


def torens(assen, st, kleur, dicht):
    """Eén of twee torens op de kerk zelf. Geen tweede grondvlak naast de weg."""
    v, poly, w, l = assen
    p = st['plan']
    soort = p.ontwerp.gevel
    basis = p.stijging
    kapel = p.ontwerp.gebruik == 'kapel'
    r = min(w * (0.26 if kapel else 0.29 if soort == 'dubbelspits' else 0.43), 0.92 if kapel else 4.3)
    top = (3.75 if kapel else min(39.0, w * 2.85)) + basis
    if soort in ('kantelen', 'romaans', 'vrijstaand'):
        top = basis + 0.65 * (top - basis)
    if p.hoogte:
        top = p.hoogte - p.goot
    if top - basis < 1.6:
        return
    if soort == 'klokkenwand':
        r = min(w * 0.52, 2.4)
        top = basis + min(top - basis, 2.35 * r)
    xz = [(0, l * 0.58)]
    if soort == 'dubbelspits':
        xz = [(-0.57 * w, l - r * 1.35), (0.57 * w, l - r * 1.35)]
    if soort in ('campanile', 'vrijstaand'):
        xz = [(-w + r * 1.25, -l + r * 1.4)]
    if soort in ('naald', 'zadeltoren', 'kantelen', 'romaans', 'lantaarn', 'ui', 'klokkenwand', 'spitskrans', 'uikap'):
        xz = [(0, l - r * 1.15)]
    for i, (x, z) in enumerate(xz):
        ruimte = poly.boundary.distance(Point(x, z)) if poly.contains(Point(x, z)) else 0
        if ruimte < 0.5:
            if len(xz) > 1:
                continue
            plek = poly.representative_point()
            x, z = plek.x, plek.y
            ruimte = poly.boundary.distance(plek)
        radius = min(r, ruimte * 0.94)
        if radius < 0.24:
            continue
        toren(Vlak(v.o, v.p(x, 0, z), v.t, v.n).deel(f"toren_{i}"), basis, top, radius, st, kleur, dicht)


def toren(v, basis, top, r, st, kleur, dicht):
    """Een kerktoren van `basis` tot `top`, in de stijl van het ontwerp, met spits en kruis. `dicht` = van dichtbij te
    zien, dus met details."""
    stijl = st['plan'].ontwerp.gevel
    h = top - basis
    kruis = min(0.078 * h, 1.42)
    eind = top - kruis
    y = basis + (0.82 if stijl in ('kantelen', 'zadeltoren', 'campanile', 'romaans', 'klokgevel') else 0.53) * h
    mat = st['wall']
    col = st['tint']
    if stijl == 'klokkenwand':
        # Smalle open klokkenstoel op de nok, met twee bronzen klokken.
        hoogte = eind - basis
        v.blok(
            0, -min(0.85, r), 1.99 * r, basis + min(0.85, r) + hoogte * 0.16, r * 0.46, STEEN, -r * 0.23, rondom=True
        )
        for x in (-0.87, 0, 0.87):
            v.blok(x * r, basis + hoogte * 0.16, r * 0.24, hoogte * 0.61, 0.46 * r, STEEN, -0.23 * r, rondom=True)
        for x in (-0.435, 0.435):
            v.blok(x * r, basis + hoogte * 0.52, r * 0.09, hoogte * 0.27, r * 0.09, DONKER, -0.045 * r, rondom=True)
            v.blok(x * r, basis + hoogte * 0.34, r * 0.34, hoogte * 0.19, r * 0.32, BRONS, -0.16 * r, rondom=True)
            v.blok(x * r, basis + hoogte * 0.31, r * 0.49, hoogte * 0.04, r * 0.45, BRONS, -0.225 * r, rondom=True)
        v.blok(0, basis + hoogte * 0.76, 2.11 * r, hoogte * 0.12, 0.6 * r, STEEN, -0.3 * r, rondom=True)
        v.blok(0, basis + hoogte * 0.88, 2.32 * r, hoogte * 0.12, 0.7 * r, kleur, -0.35 * r, rondom=True)
        v.blok(0, eind, 0.09, kruis, 0.09, DONKER, -0.045, rondom=True)
        v.blok(0, eind + kruis * 0.6, kruis * 0.64, 0.08, 0.09, DONKER, -0.045, rondom=True)
        return
    if stijl == 'klokgevel':
        v.blok(0, -0.11, 2 * r, y + 0.11, r * 0.65, col, -0.32 * r, mat, True)
        v.blok(0, y - 0.12, 2.2 * r, 0.18, 0.89 * r, STEEN, -0.44 * r, rondom=True)
        for s in (-1, 1):
            b = Vlak(v.o, v.p(0, 0, 0.33 * r * s), v.t * s, v.n * s)
            b.boog(0, basis + 0.14, r * 0.89, (y - basis) * 0.71, 0.045, DONKER)
            b.blok(0, basis + (y - basis) * 0.29, r * 0.48, 0.54, 0.12, BRONS)
    else:
        v.blok(0, -0.12, 2 * r, y + 0.12, 2 * r, col, -r, mat, True)
        v.blok(0, y - 0.18, 2.22 * r, 0.22, 2.22 * r, STEEN, -1.11 * r, rondom=True)
        if dicht:
            v.blok(0, basis + 0.13, 2.12 * r, 0.15, 2.12 * r, STEEN, -1.06 * r, rondom=True)
            for t, n in ((v.t, v.n), (-v.n, v.t), (-v.t, -v.n), (v.n, -v.t)):
                b = Vlak(v.o, v.a + n * r, t, n)
                for s in (-1, 1):
                    b.blok(s * 0.914 * r, 0.01, 0.141 * r, y - 0.14, 0.09, STEEN)
                lengte = min(1.43 * r, (y - basis) * 0.48)
                onder = y - lengte - 0.37
                for s in (-1, 1):
                    x = s * 0.375 * r
                    b.boog(x, onder, 0.54 * r, lengte, 0.033, DONKER, stijl in ('naald', 'dubbelspits'))
                    for u in (0.15, 0.31, 0.47, 0.63):
                        b.plaat(x, onder + lengte * u, 0.54 * r, 0.062, 0.047, STEEN * 0.53)
                rad = min(0.472 * r, (onder - basis) * 0.39)
                if rad > 0.32:
                    m = (onder + basis) / 2
                    b.schijf(0, m, rad, 0.041, BRONS)
                    b.schijf(0, m, rad * 0.92, 0.053, DONKER)
                    for i in range(12):
                        a = math.pi * i / 6
                        b.streep(
                            rad * 0.7 * math.sin(a),
                            m + rad * 0.7 * math.cos(a),
                            rad * 0.85 * math.sin(a),
                            m + rad * 0.85 * math.cos(a),
                            0.067,
                            0.044,
                            BRONS,
                        )
                    b.streep(0, m, rad * 0.34, m + rad * 0.63, 0.075, 0.064, WIT)
                    b.streep(0, m, -0.41 * rad, m + 0.08 * rad, 0.076, 0.073, WIT)
    if stijl == 'kantelen':
        v.blok(0, y, 2 * r, eind - y - 0.1, 2 * r, col, -r, mat, True)
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                if i or j:
                    v.blok(
                        i * r * 0.82, eind - 0.17, 0.38 * r, 0.53, 0.38 * r, STEEN, j * r * 0.82 - 0.19 * r, rondom=True
                    )
    elif stijl in ('zadeltoren', 'klokgevel'):
        d = r * (0.55 if stijl == 'klokgevel' else 1.12)
        for s in (-1, 1):
            a, b, c = v.p(-s * r, y, s * d), v.p(s * r, y, s * d), v.p(0, eind, s * d)
            v.o.tri(mat, [a, b, c], [(0, 0), (2 * r, 0), (r, eind - y)], col)
            v.o.quad(st['roof'], b, v.p(s * r, y, -s * d), v.p(0, eind, -s * d), c, kleur)
    else:
        profiel = {
            'ui': [
                (1.11, 0),
                (0.63, 0.14),
                (0.97, 0.28),
                (1.05, 0.44),
                (0.92, 0.56),
                (0.31, 0.77),
                (0.17, 0.91),
                (0, 1),
            ],
            'spitskrans': [(1.21, 0), (0.54, 0.25), (0.53, 0.45), (0.78, 0.48), (0.43, 0.57), (0, 1)],
            'uikap': [(1.08, 0), (0.51, 0.19), (0.54, 0.35), (0.83, 0.48), (0.75, 0.63), (0.22, 0.82), (0, 1)],
            'lantaarn': [(1.26, 0), (0.61, 0.26), (0.61, 0.56), (0.78, 0.59), (0.62, 0.79), (0, 1)],
            'campanile': [(1.06, 0), (0.83, 0.22), (0, 1)],
            'vrijstaand': [(1.05, 0), (0.93, 0.22), (0.62, 0.3), (0, 1)],
        }.get(stijl, [(1.22, 0), (0.91, 0.12), (0, 1)])
        aantal = 4 if stijl in ('campanile', 'romaans', 'vrijstaand') else 8

        def punt(i, f):
            a = math.tau * (i + 0.5) / aantal
            rr = f[0] * r / math.cos(math.pi / aantal)
            return v.p(rr * math.cos(a), y + f[1] * (eind - y), rr * math.sin(a))

        for laag, hoog in zip(profiel, profiel[1:]):
            for i in range(aantal):
                A, B, C, D = punt(i + 1, laag), punt(i, laag), punt(i, hoog), punt(i + 1, hoog)
                if hoog[0]:
                    v.o.quad(st['roof'], A, B, C, D, kleur)
                else:
                    v.o.tri(st['roof'], [A, B, C], [(0, 0), (r, 0), (r / 2, eind - y)], kleur)
    v.blok(0, eind - 0.12, 0.089, kruis + 0.12, 0.091, DONKER, -0.045, 'metal', True)
    v.blok(0, eind + 0.63 * kruis, 0.69 * kruis, 0.082, 0.09, DONKER, -0.045, 'metal', True)
