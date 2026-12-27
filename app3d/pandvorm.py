"""Kaartgeometrie voor de bouwdoos, intern in meters met X naar het oosten en Z naar het zuiden.
Dezelfde contour gaat naar de bestaande wereldbouwer, de gevels, de kap en het terrein.
"""

import math
import re
from collections import defaultdict

import mapbox_earcut as earcut
import numpy as np
from shapely import GEOSException, LineString, Polygon, STRtree, union_all
from shapely.ops import polygonize


def meters(waarde):
    """Ondubbelzinnige lengte, ook met decimale komma, voet en inch. Geen absolute terreinhoogtes."""
    v = str(waarde).strip().lower().replace(',', '.').replace('′', "'").replace('″', '"')
    match = re.fullmatch(
        r"(\d+(?:\.\d+)?)\s*(m|meter|metre|meters|metres|cm|mm|ft|feet|foot|')?(?:\s*(\d+(?:\.\d+)?)\s*(?:in|\"))?", v
    )
    if not match:
        return None
    getal, eenheid, inch = match.groups()
    if eenheid in ("'", "ft", "feet", "foot"):
        if inch and float(inch) >= 12:
            return None
        h = float(getal) * 0.3048 + float(inch or 0) * 0.0254
    elif inch:
        return None
    else:
        h = float(getal) * {'cm': 0.01, 'mm': 0.001}.get(eenheid, 1)
    return h if 0 <= h < 1000 and math.isfinite(h) else None


def aantal(v):
    try:
        n = float(str(v).replace(',', '.'))
    except ValueError:
        return None
    return n if 0 <= n <= 200 and math.isfinite(n) else None


def normaliseer(tags):
    """Hoogtes uit de kaart in meters. Sommige mensen schrijven `building:height` in plaats van `height`; daarna hoeft
    niemand dat meer te weten."""
    t = dict(tags)
    for k, extra in [
        ('height', 'building:height'),
        ('min_height', 'building:min_height'),
        ('roof:height', 'building:roof:height'),
    ]:
        h = meters(t.get(k))
        if h is None or k == 'height' and not h:
            h = meters(t.get(extra))
        if h is None or k == 'height' and not h:
            t.pop(k, None)
        else:
            t[k] = f'{h:.9g}'
    for k in ('building:levels', 'building:min_level', 'roof:levels'):
        n = aantal(t.get(k))
        if n is None or k == 'building:levels' and not n:
            t.pop(k, None)
        else:
            t[k] = f'{n:g}'
    return t


def maatvoering(tags, gemeten=False):
    """OSM height en levels lopen vanaf maaiveld. Reken het opgetilde stuk slechts eenmaal mee."""
    t = normaliseer(tags)
    if gemeten:
        return t, 0.0
    h = meters(t.get('height'))
    n = aantal(t.get('building:levels'))
    onder = aantal(t.get('building:min_level')) or 0
    voet = meters(t.get('min_height'))
    if voet is None:
        voet = onder * 3.0
    if h and voet >= h - 0.3 or not h and n and onder >= n:
        voet = onder = 0
    if n and voet:
        if not onder and h:
            onder = round(n * voet / h)
        elif not onder:
            onder = round(voet / 3.0)
        t['building:levels'] = str(max(1, round(n - onder)))
    if h:
        t['height'] = f'{h - voet:.9g}'
    # Een losse daklaag hoort boven de gewone bouwlagen. Een expliciete dakmaat gaat voor.
    kaplagen = aantal(t.get('roof:levels'))
    if 'roof:height' not in t and kaplagen:
        t['roof:height'] = str(kaplagen * 2.55)
    return t, voet


def geometrie(g, F):
    """Punten uit OpenStreetMap in meters van deze wereld, zonder dubbele. None als er iets niet klopt."""
    if not g or len(g) < 2 or any(not v or 'lat' not in v or 'lon' not in v for v in g):
        return None
    try:
        la, lo = np.array([(p['lat'], p['lon']) for p in g], float).T
        p = np.column_stack(F.xz(la, lo))
        if not np.isfinite(p).all():
            return None
        p = p[np.r_[True, np.any(np.diff(p, axis=0) != 0, axis=1)]]
        return p if len(p) >= 2 else None
    except (ValueError, TypeError):
        return None


def vlakken(g):
    """Alle losse veelhoeken uit een vorm van Shapely, groter dan een vierkante meter."""
    if g is None or g.is_empty:
        return
    if g.geom_type == 'Polygon':
        if g.area >= 1:
            yield g
    elif g.geom_type in ('MultiPolygon', 'GeometryCollection'):
        for p in g.geoms:
            yield from vlakken(p)


def relatie(el, F):
    """Gebouwen uit een OSM-relatie: buitenringen met hun binnenplaatsen. -> (vormen, nummers van de gebruikte lijnen),
    zodat die niet nog eens getekend worden."""
    lijnen = defaultdict(list)
    refs = set()
    for lid in el.get('members', ()):
        rol = lid.get('role') or 'outer'
        if rol not in ('outer', 'outline', 'inner'):
            continue
        p = geometrie(lid.get('geometry'), F)
        if p is None:
            continue
        lijnen[rol == 'inner'].append(LineString(p))
        if rol != 'inner' and lid.get('ref') is not None:
            refs.add(lid['ref'])
    # polygonize sluit ook uit meerdere, verschillend gerichte ways samengestelde ringen.
    buiten = list(polygonize(lijnen[False]))
    hoven = list(polygonize(lijnen[True]))
    vormen = []
    for p in buiten:
        binnen = [q for q in hoven if p.covers(q)]
        vormen.extend(vlakken(p.difference(union_all(binnen)) if binnen else p))
    return vormen, refs


def regel(poly, t, oid):
    t = dict(t)
    t.pop('gf_hoven', None)
    if poly.interiors:
        t['gf_hoven'] = [np.asarray(r.coords, float)[:-1].tolist() for r in poly.interiors]
    return np.asarray(poly.exterior.coords, float), t, oid


def grondvlak(p, t):
    return Polygon(p, t.get('gf_hoven') or [])


def kaart(elements, F):
    """Voeg leden van een relatie éénmaal toe en splits panden met afzonderlijke bouwdelen."""
    gebruikt = set()
    panden, delen = [], []
    for e in elements:
        t = e.get('tags', {})
        if e.get('type') != 'relation' or not ('building' in t or 'building:part' in t):
            continue
        if t.get('building') == 'no':
            continue
        try:
            polys, refs = relatie(e, F)
        except (GEOSException, ValueError):
            continue
        if not polys:
            continue
        gebruikt.update(refs)
        doel = delen if t.get('building:part') not in (None, 'no') else panden
        for p in polys:
            doel.append(regel(p, {**normaliseer(t), 'gf_relatie': '1'}, e.get('id', 0)))
    for e in elements:
        t = e.get('tags', {})
        if e.get('type') != 'way' or e.get('id') in gebruikt:
            continue
        deel = t.get('building:part') not in (None, 'no', 'roof')
        if t.get('location') == 'underground' or (not deel and t.get('building') in (None, 'no')):
            continue
        p = geometrie(e.get('geometry'), F)
        if p is None or len(p) < 3:
            continue
        t = normaliseer(t)
        try:
            vlak = Polygon(p)
            if not vlak.is_valid:
                vlak = vlak.buffer(0)
            for vorm in vlakken(vlak):
                (delen if deel else panden).append(regel(vorm, t, e.get('id', 0)))
        except (ValueError, GEOSException):
            continue
    return splits(panden, delen) if delen else panden


def interval(t):
    voet = meters(t.get('min_height'))
    if voet is None:
        voet = 3 * (aantal(t.get('building:min_level')) or 0)
    top = meters(t.get('height')) or 3 * (aantal(t.get('building:levels')) or 0)
    return voet, top if top > voet else math.inf


def splits(panden, delen):
    """Behoud de rest van een hoofdvolume. Een zelfstandig gemeten vleugel krijgt zijn eigen hoogte."""
    basis = [grondvlak(p, t) for p, t, _ in panden]
    index = STRtree(basis)
    per_pand = defaultdict(list)
    uit = []
    for p, t, oid in delen:
        q = grondvlak(p, t)
        if q.area < 8 or t.get('location') == 'underground' or t.get('building:part') in ('roof', 'no'):
            continue
        treffers = [(basis[i].intersection(q).area, int(i)) for i in index.query(q, predicate='intersects')]
        opp, i = max(treffers, default=(0, None))
        if i is not None and opp > q.area * 0.80:
            if basis[i].area < q.area * 0.8:
                continue
            tags = dict(panden[i][1])
            # Een totale hoogte op het hoofdpand mag een afzonderlijke lagere vleugel niet overschrijven.
            if t.get('building:levels') and not t.get('height'):
                tags.pop('height', None)
            if t.get('height') and not t.get('building:levels'):
                tags.pop('building:levels', None)
            if t.get('roof:shape') or t.get('roof:height'):
                for veld in ('roof:shape', 'roof:height', 'roof:levels', 'roof:angle'):
                    tags.pop(veld, None)
            buiten = tags.get('building', 'yes')
            tags.update(t, gf_deel=str(panden[i][2]))
            if tags.get('building', 'yes') == 'yes':
                tags['building'] = buiten
            q = q.intersection(basis[i])
            per_pand[i].append((q, tags, oid))
        elif not treffers or opp < 0.01:
            uit.append(regel(q, {**t, 'building': t.get('building', 'yes'), 'gf_deel': str(oid)}, oid))
    for i, regel_b in enumerate(panden):
        if not per_pand[i]:
            uit.append(regel_b)
            continue
        plaatsen = []
        bezet = []
        rest = basis[i]
        # Bij overlappende grondvolumes krijgt het specifiekere kleine deel de ruimte.
        for q, t, oid in sorted(per_pand[i], key=lambda item: (item[0].area, item[2])):
            # Verschillende hoogtezones kunnen op dezelfde plek staan, bijvoorbeeld
            # een toren op een lage plint. Snijd alleen volumes uit die in hoogte overlappen.
            onder, boven = interval(t)
            vlak = q
            for vorig, laag, hoog in bezet:
                if onder < hoog - 0.01 and boven > laag + 0.01:
                    vlak = vlak.difference(vorig)
            bruikbaar = [g for g in vlakken(vlak) if g.area >= 8]
            if not bruikbaar:
                continue
            for g in bruikbaar:
                plaatsen.append(regel(g, t, oid))
            bezet_deel = union_all(bruikbaar)
            bezet.append((bezet_deel, onder, boven))
            if interval(regel_b[1])[1] > onder + 0.01:
                rest = rest.difference(bezet_deel)
        uit.extend(plaatsen)
        for g in vlakken(rest):
            uit.append(regel(g, regel_b[1], regel_b[2]))
    return uit


def verrijk(panden, gegevens, F, dakvorm):
    """Behoud OSM-lagen ook als een andere bron meters levert. Expliciete OSM-meters blijven staan."""
    voorbereid = []
    for p, t, oid in panden:
        u = dict(t)
        if u.get('building:levels') and not u.get('height'):
            u['gf_kaartlagen'] = u.pop('building:levels')
        if 'roof:height' in u:
            u['gf_kaartkap'] = u['roof:height']
        u['gf_contour'] = 'OSM'
        voorbereid.append((p, u, oid))
    lijst, vormen, telling = dakvorm.voeg_samen(voorbereid, gegevens, F)
    for _, t, _ in lijst:
        t.setdefault('gf_contour', t.get('gf_source', 'aanvullende kaart'))
        if 'gf_kaartlagen' in t:
            t['building:levels'] = t.pop('gf_kaartlagen')
        if 'gf_kaartkap' in t:
            t['roof:height'] = t.pop('gf_kaartkap')
        if 'gf_vorm' in t:
            t.pop('gf_hoven', None)
    return lijst, vormen, telling


def lokaal(bron, P, t):
    """Vult een gebouw aan uit eigen gegevens (`bron`), maar alleen als er nog geen echte hoogte bekend is."""
    if t.get('height') or 'gf_vorm' in t:
        return t
    if t.get('building:levels'):
        u = dict(t)
        n = u.pop('building:levels')
        return {**bron.enrich(P, u), 'building:levels': n}
    return bron.enrich(P, t)


def driehoeken(poly):
    ringen = [np.asarray(r.coords, float)[:-1] for r in (poly.exterior, *poly.interiors)]
    xy = np.concatenate(ringen)
    einde = np.cumsum([len(r) for r in ringen], dtype=np.uint32)
    return xy[earcut.triangulate_float64(xy, einde)].reshape(-1, 3, 2)


def sluitvlak(out, P, hoven, y, mat, kleur, omhoog):
    for tri in driehoeken(Polygon(P, hoven)):
        a, b, c = tri
        teken = (b[1] - a[1]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[1] - a[1])
        q = tri if (teken > 0) == omhoog else tri[::-1]
        out.tri(mat, [np.array([x, y, z]) for x, z in q], list(q), kleur)


def hofmuren(out, hoven, base, top, st, rng, gevel, dicht):
    """Muren rond een binnenplaats, naar het hof gericht."""
    for ring in hoven:
        # Naar de open ruimte toe. De linkernormaal wijst bij deze volgorde naar het hof.
        p = np.asarray(ring, float)
        if np.dot(p[:, 0], np.roll(p[:, 1], -1)) - np.dot(p[:, 1], np.roll(p[:, 0], -1)) < 0:
            p = p[::-1]
        for a, b in zip(p, np.roll(p, -1, 0)):
            lengte = np.linalg.norm(b - a)
            if lengte < 0.05:
                continue
            v = (b - a) / lengte
            gevel(out, a, b, base, top, np.array([-v[1], v[0]]), st, rng, detailed=dicht, street=False, door=False)


def dakrichting(t):
    """Richting van het dak in graden, uit een getal of een windstreek (`NNE`). None als het er niet staat."""
    richting = str(t.get('roof:direction', '')).strip().upper()
    richtingen = 'N NNE NE ENE E ESE SE SSE S SSW SW WSW W WNW NW NNW'.split()
    if richting in richtingen:
        return richtingen.index(richting) * 22.5
    try:
        hoek = float(richting.rstrip('°').replace(',', '.'))
    except ValueError:
        return None
    return hoek % 360 if math.isfinite(hoek) else None


def meting(t, P, hoven, vorm, verschuiving, plan, voet, goot, oppervlak):
    """Verantwoording per gebouw: waar komen omtrek en hoogte vandaan, en hoe hoog is het geworden?"""
    bron = vorm.bron if vorm else t.get('gf_source', 'OSM' if t.get('height') or t.get('building:levels') else 'model')
    nok = vorm.top() if vorm else voet + (plan.hoogte or plan.goot + plan.stijging)
    return dict(
        hoogtebron=bron,
        contourbron=vorm.bron if vorm else t.get('gf_contour', 'OSM'),
        soort='dakvlakken'
        if vorm
        else 'meters'
        if plan.hoogte
        else 'verdiepingen'
        if t.get('building:levels')
        else 'schatting',
        hoeken=len(P),
        hoven=len(hoven),
        oppervlak_m2=round(float(oppervlak), 3),
        voet_m=round(float(voet), 3),
        goot_m=round(float(goot), 3),
        hoogte_m=round(float(nok), 3),
        verplaatst_m=[round(float(i), 3) for i in verschuiving],
        **({'deel_van': t['gf_deel']} if 'gf_deel' in t else {}),
    )
