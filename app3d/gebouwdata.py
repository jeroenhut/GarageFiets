"""Echte gebouwen uit open gegevens, voor heel Europa. Haalt tijdens het bouwen op wat er langs de route staat.

Drie soorten bronnen, de beste eerst:
1. 'dak'     echte dakvlakken (LoD2): Nederland (3DBAG), Duitsland (basemap.de), Zwitserland en Liechtenstein (swisstopo),
             en eigen bestanden (CityGML, CityJSON) in <bibliotheek>/gebouwen, bijvoorbeeld van Polen of Estland;
2. 'hoogte'  Frankrijk (BD TOPO): goot, nok, materiaal en verdiepingen per gebouw;
3. 'hoogte'  EUBUCCO: hoogte, verdiepingen en bouwjaar in de EU, Noorwegen, Zwitserland en het VK.
Wat geen enkele bron kent, blijft zoals het was: OpenStreetMap met de daken van Garagefiets.

Alles komt in één vorm (een 'gebouw'), in meters rond een eigen oorsprong, y = noord:
  {'id', 'bron', 'o': [lon, lat], 'v': [[ringen, [a, b, c]], ...]}   dakvlakken, hoogte boven de grond = a*x + b*y + c
  {'id', 'bron', 'o': [lon, lat], 'r': ring, 'hoogte', 'goot', 'nok', 'lagen'}   alleen hoogte
plus zo mogelijk 'jaar', 'soort' (OSM-waarde van building), 'muur' en 'dak' (OSM-waarden van het materiaal).

Per vakje van ±450 m wordt het resultaat bewaard. De tekenaar staat in dakvorm.py.
"""

from __future__ import annotations

import gzip
import io
import json
import math
import re
import struct
import threading
import time
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from app import config

VERSIE = 2  # 2: basemap.de met muren erbij, 3DBAG leest vanaf de eerste bladzijde
VERSIE_PER_BRON = {'EUBUCCO': 1}  # niets veranderd: wat al opgehaald is blijft geldig
CEL = (0.004, 0.006)  # graden noord en oost: ±450 bij 420 m
BREED = 230.0  # m aan weerszijden van de route
UA = {'User-Agent': 'Garagefiets (prive gebruik; github.com/jeroenhut/GarageFiets)'}
M = 111319.49


# --- coördinaten -----------------------------------------------------------------------------------------------------


def omreken(van, naar, x, y):
    """Coördinaten omrekenen met de PROJ-bibliotheek die bij rasterio zit. Volgorde altijd (oost, noord)."""
    from rasterio.warp import transform

    x, y = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float))
    if van == naar or not len(x):
        return x, y
    a, b = transform(f'EPSG:{van}', f'EPSG:{naar}', x.tolist(), y.tolist())
    return np.asarray(a), np.asarray(b)


def ecef_naar_llh(p):
    """Aardvaste x, y, z -> lon, lat (graden) en hoogte (m), WGS84."""
    p = np.asarray(p, float)
    a, e2 = 6378137.0, 0.00669437999014
    b = a * math.sqrt(1 - e2)
    r = np.hypot(p[..., 0], p[..., 1])
    th = np.arctan2(p[..., 2] * a, r * b)
    lat = np.arctan2(p[..., 2] + e2 / (1 - e2) * b * np.sin(th) ** 3, r - e2 * a * np.cos(th) ** 3)
    n = a / np.sqrt(1 - e2 * np.sin(lat) ** 2)
    h = r / np.cos(lat) - n
    return np.degrees(np.arctan2(p[..., 1], p[..., 0])), np.degrees(lat), h


def llh_naar_ecef(lon, lat, h):
    lon, lat = np.radians(lon), np.radians(lat)
    a, e2 = 6378137.0, 0.00669437999014
    n = a / np.sqrt(1 - e2 * np.sin(lat) ** 2)
    return np.stack(
        [(n + h) * np.cos(lat) * np.cos(lon), (n + h) * np.cos(lat) * np.sin(lon), (n * (1 - e2) + h) * np.sin(lat)], -1
    )


CRS = {7415: 28992, 5554: 25831, 5555: 25832, 5556: 25833, 7423: 4258, 4979: 4326, 9286: 28992}


def crs_code(tekst):
    """EPSG-nummer uit een srsName, ook de Duitse schrijfwijze (ETRS89_UTM32)."""
    m = re.search(r'UTM(\d\d)', tekst or '')
    if m:
        return 25800 + int(m[1])
    for c in re.findall(r'(?:EPSG\D{1,12})(\d{4,5})', tekst or ''):
        return CRS.get(int(c), int(c))
    return None


def naar_lonlat(epsg, x, y, doel):
    """(oost, noord) of andersom: kies de volgorde die bij het gezochte gebied (w, z, o, n) uitkomt."""
    best = None
    for p, q in ((x, y), (y, x)):
        try:
            lon, lat = omreken(epsg, 4326, p, q)
        except Exception:
            continue
        ok = np.isfinite(lon) & np.isfinite(lat)
        if not ok.any():
            continue
        fout = abs(np.median(lon[ok]) - (doel[0] + doel[2]) / 2) + abs(np.median(lat[ok]) - (doel[1] + doel[3]) / 2)
        if best is None or fout < best[0]:
            best = (fout, lon, lat)
    if best is None:
        raise ValueError(f'onbekend coördinatenstelsel EPSG:{epsg}')
    return best[1], best[2]


# --- dakvlakken ------------------------------------------------------------------------------------------------------


def samen(vlakken, naad=0.0):
    """Vlakken samenvoegen en naden tot 2 x naad dichten. Gemeten daken hebben splinters en punten die een millimeter naast
    elkaar liggen; daar loopt het precieze rekenen soms op vast ('unable to assign free hole'). Dan op een raster."""
    from shapely import GEOSException, make_valid, set_precision, unary_union

    for raster in (0, 0.002, 0.01, 0.05):
        try:
            v = [make_valid(set_precision(p, raster)) for p in vlakken] if raster else vlakken
            if naad:
                v = [p.buffer(naad, join_style=2) for p in v]
            heel = unary_union(v, grid_size=raster) if raster else unary_union(v)
            return heel.buffer(-naad, join_style=2) if naad else heel
        except GEOSException:
            continue
    return max(vlakken, key=lambda p: p.area)


def dakvlakken(polys, grond=None):
    """Losse vlakken (lijst van ringen met [x, y, z] in meters) -> samengevoegde dakvlakken [(polygoon, a, b, c)].
    Muren en vloeren vallen af op hun stand, dus dit werkt ook voor kale driehoeken zonder uitleg erbij."""
    from shapely import GEOSException, Polygon

    los = []
    laag = min((float(r[0][:, 2].min()) for r in polys), default=0.0) if grond is None else grond
    for ringen in polys:
        r = ringen[0]
        q = np.roll(r, -1, 0)
        n = np.array(
            [
                ((r[:, 1] - q[:, 1]) * (r[:, 2] + q[:, 2])).sum(),
                ((r[:, 2] - q[:, 2]) * (r[:, 0] + q[:, 0])).sum(),
                ((r[:, 0] - q[:, 0]) * (r[:, 1] + q[:, 1])).sum(),
            ]
        )
        ln = np.linalg.norm(n)
        if ln < 1e-3 or abs(n[2]) / ln < 0.12:  # muur of niets
            continue
        n = n / ln * np.sign(n[2])
        z = r[:, 2]
        if n[2] > 0.985 and z.max() < laag + 0.4:  # vloer
            continue
        try:
            p = Polygon(r[:, :2], [h[:, :2] for h in ringen[1:]])
            if not p.is_valid:
                p = p.buffer(0)
        except (ValueError, GEOSException):
            continue
        if p.is_empty or p.area < 1e-3:
            continue
        c = r.mean(0)
        a, b = -n[0] / n[2], -n[1] / n[2]
        los.append((p.area, p, a, b, float(c[2] - a * c[0] - b * c[1]), n, r))
    los.sort(key=lambda s: -s[0])
    groepen = []
    for opp, p, a, b, c, n, r in los[:4000]:
        for g in groepen:
            if g['n'] @ n > 0.9975 and np.abs(g['a'] * r[:, 0] + g['b'] * r[:, 1] + g['c'] - r[:, 2]).max() < 0.13:
                g['p'].append(p)
                break
        else:
            groepen.append(dict(a=a, b=b, c=c, n=n, p=[p]))
    uit = []
    for g in groepen:
        heel = samen(g['p'], 0.012)
        for p in getattr(heel, 'geoms', [heel]):
            p = p.simplify(0.03)
            if not p.is_valid:
                p = max(getattr(p.buffer(0), 'geoms', [p.buffer(0)]), key=lambda q: q.area, default=p)
            if p.geom_type == 'Polygon' and p.area > 0.5:
                uit.append((p, g['a'], g['b'], g['c']))
    # vlakken die helemaal onder een ander vlak liggen (onderkant van een overstek, binnenvloer) zie je nooit
    if 1 < len(uit) < 60:
        blijf = []
        for i, (p, a, b, c) in enumerate(uit):
            m = p.representative_point()
            hoogte = a * m.x + b * m.y + c
            erboven = [
                q
                for j, (q, d, e, f) in enumerate(uit)
                if j != i and q.intersects(p) and d * m.x + e * m.y + f > hoogte + 0.02
            ]
            try:
                bloot = not erboven or p.difference(samen(erboven)).area > 0.12 * p.area
            except GEOSException:
                bloot = True
            if bloot:
                blijf.append((p, a, b, c))
        uit = blijf
    return uit


def _gebouw(ident, bron, lon, lat, z, ringen, grond=None, **extra):
    """lon/lat/z van alle punten plus vlakken als lijsten van ringen met puntnummers -> gebouw met dakvlakken."""
    o = [float(np.mean(lon)), float(np.mean(lat))]
    k = M * math.cos(math.radians(o[1]))
    xyz = np.column_stack([(lon - o[0]) * k, (lat - o[1]) * M, z])
    grond = float(np.min(z)) if grond is None else float(grond)
    try:
        vl = dakvlakken([[xyz[r] for r in rs] for rs in ringen], grond)
    except Exception as e:  # één kapot gebouw mag nooit een heel vakje kosten (13.4)
        print(f'Gebouwen: {bron} {ident} overgeslagen ({e})')
        return None
    if not vl:
        return None
    top = max(float((a * np.array(p.exterior.xy[0]) + b * np.array(p.exterior.xy[1]) + c).max()) for p, a, b, c in vl)
    if not 1.8 <= top - grond <= 330:
        return None
    rond = lambda r: [[round(x, 2), round(y, 2)] for x, y in list(r.coords)[:-1]]
    v = [
        [[rond(p.exterior), *map(rond, p.interiors)], [round(a, 4), round(b, 4), round(c - grond, 3)]]
        for p, a, b, c in vl
    ]
    return {'id': str(ident), 'bron': bron, 'o': [round(o[0], 7), round(o[1], 7)], 'v': v, **_schoon(extra)}


def _schoon(d):
    return {k: v for k, v in d.items() if v not in (None, '', 'nan')}


def _jaar(v):
    m = re.search(r'\d{4}', str(v or ''))
    return int(m[0]) if m and 1000 < int(m[0]) < 2100 else None


# --- bestandsvormen: CityJSON, CityGML, 3D Tiles ---------------------------------------------------------------------


def lees_cityjson(objecten, punten, omzet, epsg, doel, bron):
    """Gebouwen uit CityJSON (los bestand of een CityJSONFeature). Hoogste detail telt, bij gelijk detail de dakvlakken."""
    p = np.asarray(punten, float).reshape(-1, 3)
    if omzet:
        p = p * np.asarray(omzet['scale']) + np.asarray(omzet['translate'])
    if not len(p):
        return []
    lon, lat = naar_lonlat(epsg, p[:, 0], p[:, 1], doel)
    uit = []
    for ident, ob in objecten.items():
        if ob.get('type') != 'Building':
            continue
        geo = list(ob.get('geometry') or [])
        for kind in ob.get('children') or []:
            geo += (objecten.get(kind) or {}).get('geometry') or []
        geo = [g for g in geo if g.get('type') in ('Solid', 'MultiSurface', 'CompositeSurface') and g.get('boundaries')]
        if not geo:
            continue
        lod = max(float(g.get('lod') or 0) for g in geo)
        ringen = []
        for g in geo:
            if float(g.get('lod') or 0) < lod:
                continue
            schalen = g['boundaries'] if g['type'] == 'Solid' else [g['boundaries']]
            sem = g.get('semantics') or {}
            soorten = [s.get('type') for s in sem.get('surfaces', [])]
            waarden = sem.get('values') or []
            waarden = waarden if g['type'] == 'Solid' else [waarden]
            for i, schaal in enumerate(schalen):
                ws = waarden[i] if i < len(waarden) and waarden[i] else [None] * len(schaal)
                for vlak, w in zip(schaal, ws):
                    if w is None or soorten[w] == 'RoofSurface':
                        ringen.append([r for r in vlak if len(r) >= 3])
        ringen = [r for r in ringen if r]
        if not ringen:
            continue
        a = ob.get('attributes') or {}
        ids = np.unique(np.concatenate([np.asarray(r) for rs in ringen for r in rs]))
        terug = {int(k): i for i, k in enumerate(ids)}
        maaiveld = a.get('b3_h_maaiveld')
        if maaiveld is None:
            alle = np.unique(_plat([g['boundaries'] for g in geo]))
            maaiveld = p[alle, 2].min()
        extra = dict(jaar=_jaar(a.get('oorspronkelijkbouwjaar') or a.get('yearOfConstruction')))
        slecht = str(a.get('b3_dak_type') or '') in ('no points', 'no planes', 'unknown')
        nieuw = [[np.array([terug[int(k)] for k in r]) for r in rs] for rs in ringen]
        b = None if slecht else _gebouw(ident, bron, lon[ids], lat[ids], p[ids, 2], nieuw, maaiveld, **extra)
        if b:
            uit.append(b)
    return uit


def _plat(v):
    """Alle getallen uit een geneste lijst, zonder volgorde. Gebruikt om te zien welke punten een gebouw nodig heeft."""
    uit = []
    stapel = [v]
    while stapel:
        x = stapel.pop()
        if isinstance(x, list):
            stapel.extend(x)
        else:
            uit.append(int(x))
    return np.array(uit, int)


def lees_citygml(stroom, doel, bron):
    """Gebouwen uit CityGML 1.0 of 2.0 (LoD2). Leest stuk voor stuk, dus ook bestanden van honderden MB."""
    import xml.etree.ElementTree as ET

    kaal = lambda e: e.tag.rsplit('}', 1)[-1]
    epsg, uit, punten = None, [], []
    marge = 0.01

    def ring(e):
        t = [x.text or '' for x in e.iter() if kaal(x) == 'posList'] or [
            x.text or '' for x in e.iter() if kaal(x) == 'pos'
        ]
        q = np.array(' '.join(t).split(), float)
        q = q[: len(q) // 3 * 3].reshape(-1, 3)
        return q[:-1] if len(q) > 3 and np.allclose(q[0], q[-1]) else q

    for _, el in ET.iterparse(stroom, events=('end',)):
        naam = kaal(el)
        if epsg is None and el.get('srsName'):
            epsg = crs_code(el.get('srsName'))
        if naam != 'cityObjectMember':
            continue
        for g in [e for e in el.iter() if kaal(e) == 'Building']:
            if epsg is None:
                epsg = next((crs_code(e.get('srsName')) for e in g.iter() if e.get('srsName')), None) or 25832
            daken = [e for e in g.iter() if kaal(e) == 'RoofSurface']
            punten, ringen, laag = [], [], math.inf
            for e in g.iter():
                if kaal(e) in ('posList', 'pos') and e.text:
                    laag = min(laag, float(np.array(e.text.split(), float)[2::3].min(initial=math.inf)))
            for deel in daken or [g]:
                for pol in (e for e in deel.iter() if kaal(e) in ('Polygon', 'Triangle')):
                    rs = []
                    for kant in ('exterior', 'interior'):
                        for r in (e for e in pol if kaal(e) == kant):
                            q = ring(r)
                            if len(q) >= 3:
                                n = sum(map(len, punten))
                                punten.append(q)
                                rs.append(np.arange(n, n + len(q)))
                    if rs:
                        ringen.append(rs)
            if not ringen:
                continue
            p = np.concatenate(punten)
            lon, lat = naar_lonlat(epsg, p[:, 0], p[:, 1], doel)
            if not (doel[0] - marge < lon.mean() < doel[2] + marge and doel[1] - marge < lat.mean() < doel[3] + marge):
                continue
            jaar = next((_jaar(e.text) for e in g.iter() if kaal(e) == 'yearOfConstruction'), None)
            ident = next((v for k, v in g.attrib.items() if k.endswith('id')), f'{lon.mean():.6f}_{lat.mean():.6f}')
            b = _gebouw(ident, bron, lon, lat, p[:, 2], ringen, laag, jaar=jaar)
            if b:
                uit.append(b)
        el.clear()
    return uit


TYPES = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
MAAT = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
Y_OMHOOG = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)


def lees_glb(data):
    """Driehoeken uit een GLB: [(punten (n, 3), driehoeken (m, 3), nummer per punt of None)], assen zoals in het bestand."""
    if data[:4] != b'glTF':
        raise ValueError('geen GLB')
    pos, stuk = 12, {}
    while pos + 8 <= len(data):
        n, soort = struct.unpack_from('<II', data, pos)
        stuk.setdefault(soort, data[pos + 8 : pos + 8 + n])
        pos += 8 + n
    js, buf = json.loads(stuk[0x4E4F534A]), stuk.get(0x004E4942, b'')

    def lees(i):
        ac = js['accessors'][i]
        dt, k = np.dtype(TYPES[ac['componentType']]), MAAT[ac['type']]
        if 'bufferView' not in ac:
            return np.zeros((ac['count'], k))
        bv = js['bufferViews'][ac['bufferView']]
        if 'EXT_meshopt_compression' in bv.get('extensions', {}):
            raise ValueError('compressie (meshopt) die deze versie niet kan lezen')
        begin, stap = bv.get('byteOffset', 0) + ac.get('byteOffset', 0), bv.get('byteStride') or dt.itemsize * k
        rij = np.lib.stride_tricks.as_strided(
            np.frombuffer(buf, np.uint8, offset=begin, count=stap * (ac['count'] - 1) + dt.itemsize * k),
            (ac['count'], dt.itemsize * k),
            (stap, 1),
        )
        a = np.ascontiguousarray(rij).view(dt).reshape(ac['count'], k)
        if ac.get('normalized') and dt.kind in 'iu':
            a = np.maximum(a / np.iinfo(dt).max, -1.0)
        return a

    def zelfde_gebouw(pr, nr):
        """Dak en muren van één huis hebben soms elk een eigen nummer (basemap.de: 'surface' = roof of wall). Dan staat in de
        tabel twee keer hetzelfde gml_id. Zonder deze stap zijn het losse daken, en die liggen op de grond (vóór 15.1)."""
        try:
            fid = pr['extensions']['EXT_mesh_features']['featureIds'][0]
            tabel = js['extensions']['EXT_structural_metadata']['propertyTables'][fid['propertyTable']]
            kolom = next(v for k, v in tabel['properties'].items() if re.search(r'gml_?id|building_?id|^id$', k, re.I))
            if kolom.get('stringOffsetType', 'UINT32') != 'UINT32':
                return nr

            def ruw(i):
                bv = js['bufferViews'][i]
                return buf[bv.get('byteOffset', 0) : bv.get('byteOffset', 0) + bv['byteLength']]

            grens = np.frombuffer(ruw(kolom['stringOffsets']), '<u4', count=tabel['count'] + 1)
            tekst = ruw(kolom['values'])
        except (KeyError, IndexError, TypeError, StopIteration, ValueError):
            return nr
        eerste: dict = {}
        naar = np.array([eerste.setdefault(tekst[a:b], i) for i, (a, b) in enumerate(zip(grens[:-1], grens[1:]))])
        return np.where((nr >= 0) & (nr < len(naar)), naar[np.clip(nr, 0, len(naar) - 1)], nr)

    uit = []

    def loop(i, m):
        nd = js['nodes'][i]
        if 'matrix' in nd:
            m = m @ np.array(nd['matrix'], float).reshape(4, 4).T
        else:
            eigen = np.eye(4)
            x, y, z, w = nd.get('rotation', (0, 0, 0, 1))
            eigen[:3, :3] = np.array(
                [
                    [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                    [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                    [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
                ]
            ) * np.array(nd.get('scale', (1, 1, 1)))
            eigen[:3, 3] = nd.get('translation', (0, 0, 0))
            m = m @ eigen
        if 'mesh' in nd:
            for pr in js['meshes'][nd['mesh']]['primitives']:
                if pr.get('mode', 4) != 4:
                    continue
                at = pr['attributes']
                sleutel = next((k for k in ('_FEATURE_ID_0', '_BATCHID', 'BATCHID', '_FEATURE_ID') if k in at), None)
                dr = pr.get('extensions', {}).get('KHR_draco_mesh_compression')
                if dr:
                    p, f, nr = _draco(js, buf, dr, sleutel)
                else:
                    p = lees(at['POSITION']).astype(float)
                    f = lees(pr['indices']).ravel().astype(int) if 'indices' in pr else np.arange(len(p))
                    f = f[: len(f) // 3 * 3].reshape(-1, 3)
                    nr = np.round(lees(at[sleutel])[:, 0]).astype(int) if sleutel else None
                if nr is not None:
                    nr = zelfde_gebouw(pr, nr)
                uit.append((np.column_stack([p, np.ones(len(p))]) @ m[:3].T, f, nr))
        for k in nd.get('children', []):
            loop(k, m)

    for i in js['scenes'][js.get('scene', 0)]['nodes'] if js.get('scenes') else range(len(js.get('nodes', []))):
        loop(i, np.eye(4))
    midden = js.get('extensions', {}).get('CESIUM_RTC', {}).get('center')
    return uit, midden, str(js.get('asset', {}).get('gltfUpAxis', 'Y')).upper()


def _draco(js, buf, dr, sleutel):
    """Pakt een met Draco samengeperst model uit. -> (punten, driehoeken, gebouwnummer per punt of None)"""
    try:
        import DracoPy
    except ImportError as e:
        raise ValueError('pakket DracoPy ontbreekt (start.bat installeert het)') from e
    bv = js['bufferViews'][dr['bufferView']]
    b = bv.get('byteOffset', 0)
    m = DracoPy.decode(bytes(buf[b : b + bv['byteLength']]))
    nr = None
    if sleutel and sleutel in dr.get('attributes', {}):
        for a in getattr(m, 'attributes', None) or []:
            if a.get('unique_id') == dr['attributes'][sleutel]:
                nr = np.round(np.asarray(a['data']).reshape(len(m.points), -1)[:, 0]).astype(int)
    return np.asarray(m.points, float), np.asarray(m.faces, int).reshape(-1, 3), nr


def lees_tegel(data):
    """Inhoud van een 3D Tile (b3dm, glb of cmpt) -> zelfde als lees_glb, plus het middelpunt."""
    if data[:4] == b'cmpt':
        n, pos, uit = struct.unpack_from('<I', data, 12)[0], 16, []
        for _ in range(n):
            lengte = struct.unpack_from('<I', data, pos + 8)[0]
            uit += lees_tegel(data[pos : pos + lengte])
            pos += lengte
        return uit
    midden = None
    if data[:4] == b'b3dm':
        fj, fb, bj, bb = struct.unpack_from('<IIII', data, 12)
        if fj:
            midden = json.loads(data[28 : 28 + fj]).get('RTC_CENTER')
        data = data[28 + fj + fb + bj + bb :]
    delen, eigen, as_ = lees_glb(data)
    return [(delen, midden or eigen, as_)]


# --- ophalen ---------------------------------------------------------------------------------------------------------


class Net:
    """Ophalen met een paar pogingen. fetch(url, params) is te vervangen, zodat tests geen internet nodig hebben."""

    def __init__(self, fetch=None):
        self.fetch, self.client, self.slot = fetch, None, threading.Lock()
        self.rust = 0.0  # tot dan vragen we niets: een dienst zei dat het te snel ging

    def get(self, url, params=None, headers=None):
        """Haalt een adres op, met drie pogingen bij een drukke dienst. Tests geven hun eigen `fetch` mee en gebruiken
        zo geen internet."""
        if self.fetch:
            data = self.fetch(url, params)
        else:
            import httpx

            with self.slot:
                self.client = self.client or httpx.Client(timeout=45, headers=UA, follow_redirects=True)
            druk = 0
            poging = 0
            while True:
                try:
                    time.sleep(max(0.0, self.rust - time.monotonic()))
                    r = self.client.get(url, params=params, headers=headers)
                    if r.status_code == 429 and druk < 5:  # te snel: wachten zo lang als hij vraagt, en alle draden mee
                        druk += 1
                        vraagt = r.headers.get('Retry-After', '')
                        self.rust = time.monotonic() + min(60.0, float(vraagt) if vraagt.isdigit() else 2.0 * 2**druk)
                        continue
                    if r.status_code in (429, 500, 502, 503, 504) and poging < 2:
                        raise httpx.TransportError(f'antwoord {r.status_code}')
                    r.raise_for_status()
                    data = r.content
                    break
                except httpx.TransportError:
                    if poging == 2:
                        raise
                    time.sleep(1.5 * (poging + 1))
                    poging += 1
        return gzip.decompress(data) if data[:2] == b'\x1f\x8b' else data

    def json(self, url, params=None):
        return json.loads(self.get(url, params))


def uitleg(e):
    """Fout in gewone woorden, zonder lange webadressen."""
    antwoord = getattr(getattr(e, 'response', None), 'status_code', None)
    if antwoord:
        return f'de dienst antwoordt met code {antwoord}'
    soort = type(e).__name__
    if 'Timeout' in soort:
        return 'de dienst antwoordt niet op tijd'
    if soort in ('ConnectError', 'ProxyError', 'ReadError', 'RemoteProtocolError'):
        return 'geen verbinding met de dienst'
    return (str(e) or soort).split('\n')[0][:160]


class Bron:
    """Een dienst met echte gebouwen. Een nieuwe bron is een klasse met `haal`, die gebouwen in de gezamenlijke vorm
    teruggeeft. `soort` zegt of er dakvlakken in zitten of alleen hoogtes."""

    soort = 'dak'

    def __init__(self, naam, land, gebied, credit, proef, url=''):
        self.naam, self.land, self.gebied, self.credit, self.proef, self.url = naam, land, gebied, credit, proef, url

    def raakt(self, cel):
        return any(cel[0] < o and cel[2] > w and cel[1] < n and cel[3] > z for w, z, o, n in self.gebied)

    def haal(self, net, cel):
        raise NotImplementedError


class DrieDBag(Bron):
    """Nederland. API van 3DBAG: gebouwen per rechthoek in Rijksdriehoek, als CityJSON."""

    def haal(self, net, cel):
        """Alle Nederlandse gebouwen in het vak, met dakvlakken. De dienst geeft er 100 per keer."""
        x, y = omreken(4326, 28992, [cel[0], cel[2], cel[0], cel[2]], [cel[1], cel[1], cel[3], cel[3]])
        kader = f'{x.min():.0f},{y.min():.0f},{x.max():.0f},{y.max():.0f}'
        uit, start, stap = [], 1, 100  # de dienst telt vanaf 1; offset=0 geeft een lege lijst zonder foutmelding
        for _ in range(80):
            d = net.json(self.url, {'bbox': kader, 'limit': stap, 'offset': start})
            omzet = (d.get('metadata') or {}).get('transform') or d.get('transform')
            rij = d.get('features') or []
            for f in rij:
                eigen = f.get('feature') or f
                uit += lees_cityjson(
                    eigen['CityObjects'], eigen['vertices'], f.get('transform') or omzet, 28992, cel, self.naam
                )
            start += stap
            if not rij and start == 1 + stap and int(d.get('numberMatched') or 0):
                raise ValueError('de dienst telt gebouwen, maar geeft een lege lijst')
            if not rij or start > int(d.get('numberMatched') or 0):
                break
        return uit


class Tegels(Bron):
    """Landelijke 3D Tiles: de boom van tegels aflopen en alleen openen wat het vakje raakt."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.boom, self.inhoud, self.slot = {}, {}, threading.Lock()

    def _json(self, net, url):
        with self.slot:
            if url not in self.boom:
                self.boom[url] = net.json(url)
            return self.boom[url]

    @staticmethod
    def _kader(vol, m):
        """Het gebied (west, zuid, oost, noord) van een 3D-tegel. De standaard kent drie manieren om dat op te
        schrijven."""
        if 'region' in vol:
            w, z, o, n = np.degrees(vol['region'][:4])
            return w, z, o, n
        if 'box' in vol:
            b = np.array(vol['box'], float).reshape(4, 3)
            h = np.array([[i, j, k] for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]) @ b[1:] + b[0]
        elif 'sphere' in vol:
            *c, r = vol['sphere']
            h = np.array(c) + r * np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]])
        else:
            return None
        h = np.column_stack([h, np.ones(len(h))]) @ m[:3].T
        lon, lat, _ = ecef_naar_llh(h)
        return lon.min(), lat.min(), lon.max(), lat.max()

    def tegels(self, net, cel):
        """Loopt de boom van een 3D Tiles-bestand af en geeft de fijnste tegels die het vak raken."""
        from urllib.parse import urljoin

        uit = []

        def loop(t, basis, m, wijze, diep):
            if 'transform' in t:
                m = m @ np.array(t['transform'], float).reshape(4, 4).T
            k = self._kader(t.get('boundingVolume') or {}, m)
            if k and not (cel[0] < k[2] and cel[2] > k[0] and cel[1] < k[3] and cel[3] > k[1]):
                return
            wijze = str(t.get('refine') or t.get('refine:') or wijze).upper()
            if t.get('implicitTiling') or 'implicit' in json.dumps(t.get('extensions') or {}):
                raise ValueError('tegelindeling die deze versie niet kent')
            kinderen = t.get('children') or []
            for c in t.get('contents') or ([t['content']] if t.get('content') else []):
                url = urljoin(basis, c.get('uri') or c.get('url') or '')
                if url.split('?')[0].endswith('.json'):
                    if diep < 12:
                        d = self._json(net, url)
                        loop(d['root'], url, m, wijze, diep + 1)
                elif wijze == 'ADD' or not kinderen:
                    uit.append((url, m, k))
            for kind in kinderen:
                loop(kind, basis, m, wijze, diep)

        d = self._json(net, self.url)
        loop(d['root'], self.url, np.eye(4), 'REPLACE', 0)
        return uit

    def haal(self, net, cel):
        """Alle gebouwen in het vak uit 3D-tegels. Een tegel beslaat vaak meer vakken en blijft daarom even in het
        geheugen."""
        uit = []
        for url, m, kader in self.tegels(net, cel):
            with self.slot:
                klaar = self.inhoud.get(url)
            if klaar is None:
                klaar = self._tegel(net.get(url), url, m, kader or cel)
                with self.slot:
                    if len(self.inhoud) > 60:
                        self.inhoud.pop(next(iter(self.inhoud)))
                    self.inhoud[url] = klaar
            for (
                naam,
                lon,
                lat,
                h,
                ringen,
            ) in klaar:  # pas uitwerken wat in dit vakje ligt: een tegel kan heel groot zijn
                if cel[0] <= lon.mean() < cel[2] and cel[1] <= lat.mean() < cel[3]:
                    b = _gebouw(naam, self.naam, lon, lat, h, ringen)
                    if b:
                        uit.append(b)
        return uit

    def _tegel(self, data, url, m, kader):
        """Maakt van één tegel losse gebouwen. Diensten zijn het niet eens over welke as omhoog wijst; we proberen beide
        en nemen de stand die op de goede plek uitkomt. Zonder nummers telt wat aan elkaar vastzit als één gebouw."""
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components

        cx, cy = (kader[0] + kader[2]) / 2, (kader[1] + kader[3]) / 2
        uit = []
        for delen, midden, as_ in lees_tegel(data):
            for di, (p, f, nr) in enumerate(delen):
                if not len(f):
                    continue
                keuzes = []
                for draai in (Y_OMHOOG, np.eye(4)) if as_ != 'Z' else (np.eye(4), Y_OMHOOG):
                    q = np.column_stack([p, np.ones(len(p))]) @ draai[:3].T
                    if midden is not None:
                        q = q + np.asarray(midden, float)
                    q = np.column_stack([q, np.ones(len(q))]) @ m[:3].T
                    lon, lat, h = ecef_naar_llh(q)
                    ver = math.hypot((np.median(lon) - cx) * math.cos(math.radians(cy)), np.median(lat) - cy) * M
                    keuzes.append((ver, lon, lat, h))
                ruim = 3000 + math.hypot((kader[2] - kader[0]) * 0.6, kader[3] - kader[1]) * M
                ver, lon, lat, h = keuzes[0] if keuzes[0][0] < ruim else min(keuzes, key=lambda k: k[0])
                if ver > ruim or np.abs(h).max() > 9000:
                    raise ValueError('ligging van de tegel klopt niet')
                if nr is None:  # geen nummers: wat aan elkaar vastzit is één gebouw
                    _, gelijk = np.unique(
                        np.round(np.column_stack([lon * 7e4, lat * M, h]), 2), axis=0, return_inverse=True
                    )
                    g = gelijk.ravel()[f]
                    n = int(gelijk.max()) + 1
                    a, b = np.r_[g[:, 0], g[:, 1]], np.r_[g[:, 1], g[:, 2]]
                    nr = connected_components(coo_matrix((np.ones(len(a)), (a, b)), (n, n)))[1][gelijk.ravel()]
                fnr = nr[f[:, 0]]
                orde = np.argsort(fnr, kind='stable')
                for groep in np.split(orde, np.flatnonzero(np.diff(fnr[orde])) + 1):
                    ids, terug = np.unique(f[groep], return_inverse=True)
                    naam = f'{url.rsplit("/", 1)[-1]}:{di}:{int(fnr[groep[0]])}'
                    ringen = [[r] for r in terug.reshape(-1, 3)]
                    uit.append((naam, lon[ids], lat[ids], h[ids], ringen))
        return uit


FR_MUUR = {'1': 'stone', '2': 'stone', '3': 'concrete', '4': 'brick', '5': 'render', '6': 'wood'}
FR_DAK = {'1': 'roof_tiles', '2': 'slate', '3': 'metal', '4': 'concrete'}
FR_SOORT = {'Industriel': 'industrial', 'Commercial et services': 'commercial', 'Agricole': 'barn', 'Annexe': 'garage'}


class BdTopo(Bron):
    """Frankrijk. BD TOPO van IGN: hoogte van de goot en de nok, verdiepingen en materialen per gebouw."""

    soort = 'hoogte'

    def haal(self, net, cel):
        """Alle Franse gebouwen in het vak uit BD TOPO, met goot- en nokhoogte."""
        x, y = omreken(4326, 2154, [cel[0], cel[2], cel[0], cel[2]], [cel[1], cel[1], cel[3], cel[3]])
        uit, start, stap = [], 0, 1000
        for _ in range(20):
            d = net.json(
                self.url,
                dict(
                    SERVICE='WFS',
                    VERSION='2.0.0',
                    REQUEST='GetFeature',
                    TYPENAMES='BDTOPO_V3:batiment',
                    OUTPUTFORMAT='application/json',
                    SRSNAME='EPSG:2154',
                    BBOX=f'{x.min():.0f},{y.min():.0f},{x.max():.0f},{y.max():.0f},EPSG:2154',
                    COUNT=stap,
                    STARTINDEX=start,
                ),
            )
            rij = d.get('features') or []
            for f in rij:
                uit += self._een(f, cel)
            start += stap
            if len(rij) < stap:
                break
        return uit

    def _een(self, f, cel):
        """Eén Frans gebouw in de gezamenlijke vorm. Gesloopt, gepland of licht bouwwerk valt af."""
        geo, p = f.get('geometry') or {}, f.get('properties') or {}
        if p.get('etat_de_l_objet') not in (None, 'En service') or p.get('construction_legere') is True:
            return []
        ringen = {'Polygon': [geo.get('coordinates')], 'MultiPolygon': geo.get('coordinates')}.get(
            geo.get('type')
        ) or []

        def getal(k):
            try:
                return float(p.get(k))
            except (TypeError, ValueError):
                return None

        goot, grond, dak = getal('hauteur'), getal('altitude_minimale_sol'), getal('altitude_maximale_toit')
        nok = dak - grond if dak and grond else None
        if goot and nok and not goot - 0.3 <= nok <= goot + 14:
            nok = None
        muur, bedekking = (str(p.get(k) or '').strip()[:1] for k in ('materiaux_des_murs', 'materiaux_de_la_toiture'))
        return [
            b
            for i, r in enumerate(ringen)
            if (
                b := _omtrek(
                    f"{p.get('cleabs') or f.get('id')}:{i}",
                    self.naam,
                    np.array([q[:2] for q in r[0]], float),
                    2154,
                    cel,
                    goot=goot,
                    nok=nok,
                    hoogte=nok or goot,
                    lagen=getal('nombre_d_etages'),
                    jaar=_jaar(p.get('date_d_apparition')),
                    muur=FR_MUUR.get(muur),
                    dak=FR_DAK.get(bedekking),
                    soort=FR_SOORT.get(p.get('usage_1'))
                    or {'Eglise': 'church', 'Chapelle': 'chapel', 'Serre': 'greenhouse'}.get(p.get('nature')),
                )
            )
        ]


def _omtrek(ident, bron, ring, epsg, doel, **extra):
    """Een gebouw waarvan we alleen de omtrek en hoogte kennen, in de gezamenlijke vorm: meters rond een eigen
    middelpunt."""
    if len(ring) < 4:
        return None
    lon, lat = naar_lonlat(epsg, ring[:, 0], ring[:, 1], doel) if epsg != 4326 else ring.T
    o = [float(lon.mean()), float(lat.mean())]
    k = M * math.cos(math.radians(o[1]))
    r = [[round(float((a - o[0]) * k), 2), round(float((b - o[1]) * M), 2)] for a, b in zip(lon[:-1], lat[:-1])]
    return {'id': str(ident), 'bron': bron, 'o': [round(o[0], 7), round(o[1], 7)], 'r': r, **_schoon(extra)}


EU_SOORT = {
    'detached': 'detached',
    'semi-detached': 'semidetached_house',
    'terraced': 'terrace',
    'apartment': 'apartments',
    'industrial': 'industrial',
    'commercial': 'commercial',
    'public': 'public',
    'agricultural': 'barn',
}


def _kolom(t, pad):
    """Kolom 'bbox.xmin' of 'xmin' uit een pyarrow-tabel."""
    kop, *rest = pad.split('.')
    k = t.column(kop).combine_chunks()
    for r in rest:
        k = k.field(r)
    return k.to_numpy(zero_copy_only=False)


def _in_een(cx, cy, kaders, ruim):
    """Ligt dit punt in een van de kaders, met `ruim` meter speling? Per punt ja of nee."""
    uit = np.zeros(len(cx), bool)
    for a, b, c, d in kaders:
        uit |= (cx >= a - ruim) & (cx < c + ruim) & (cy >= b - ruim) & (cy < d + ruim)
    return uit


class Eubucco(Bron):
    """Europa. Eén groot bestand per streek (NUTS 2) op een server; we lezen er alleen de stukken uit die nodig zijn."""

    soort = 'hoogte'
    streken = (
        'https://gisco-services.ec.europa.eu/distribution/v2/nuts/geojson/NUTS_RG_03M_{jaar}_4326_LEVL_{niveau}.geojson'
    )

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.kaart, self.open_, self.slot = {}, {}, threading.RLock()
        self.wil = None  # kaders van alle vakjes die we nog moeten halen
        self.stuk, self.sloten = {}, {}  # (streek, nummer) -> gebouwen uit dat stuk van het bestand, en een slot erbij
        self.lezers = {}  # streek -> open bestanden die nu niemand gebruikt

    def straks(self, cellen):
        """Deze vakjes komen er allemaal aan. Dan kan elk stuk van het bestand één keer opgehaald worden, en bewaren we er
        alleen uit wat een van die vakjes nodig heeft."""
        self.wil, self.stuk = np.array([self._kader(c) for c in cellen]), {}

    @staticmethod
    def _kader(cel):
        x, y = omreken(4326, 3035, [cel[0], cel[2], cel[0], cel[2]], [cel[1], cel[1], cel[3], cel[3]])
        return x.min(), y.min(), x.max(), y.max()

    def _streek(self, net, niveau, jaar, lon, lat):
        """Naam van de Europese streek (NUTS) waarin dit punt ligt. Zo heet het bestand dat we nodig hebben."""
        from shapely import Point, STRtree
        from shapely.geometry import shape

        if (niveau, jaar) not in self.kaart:
            d = net.json(self.streken.format(jaar=jaar, niveau=niveau))
            vorm = [shape(f['geometry']) for f in d['features']]
            self.kaart[niveau, jaar] = (STRtree(vorm), vorm, [f['properties']['NUTS_ID'] for f in d['features']])
        boom, vorm, namen = self.kaart[niveau, jaar]
        p = Point(lon, lat)
        i = boom.query_nearest(p, max_distance=0.15)
        return namen[int(i[0])] if len(i) else None

    def _bestand(self, net, streek):
        """Opent het bestand van een streek op afstand, zonder het helemaal te downloaden (zie _Ver). Ook een fout wordt
        onthouden."""
        if streek not in self.open_:
            try:
                f = self._lezer(net, streek)
            except Exception as e:
                f = e
            self.open_[streek] = f
        return self.open_[streek]

    def haal(self, net, cel):
        """Alle gebouwen in het vak uit EUBUCCO, voor landen zonder betere bron."""
        try:
            import pyarrow  # noqa: F401
        except ImportError as e:
            raise ValueError('pakket pyarrow ontbreekt (start.bat installeert het)') from e
        with self.slot:
            lon, lat = (cel[0] + cel[2]) / 2, (cel[1] + cel[3]) / 2
            f = fout = None
            for jaar in (2024, 2021):  # de indeling van streken verandert soms
                try:
                    s = self._streek(net, 2, jaar, lon, lat)
                except Exception as e:
                    fout = e
                    continue
                if s is None:
                    return []
                f = self._bestand(net, s)
                if not isinstance(f, Exception):
                    break
                fout, f = f, None
            if f is None:
                raise ValueError(f'streek niet te openen: {uitleg(fout)}')
            groepen, namen, plek = self._zoek(net, f, cel, lon, lat)
        kader, uit = self._kader(cel), []
        for g in groepen:
            t, geo, b = self._groep(net, f, s, g, namen, plek, kader)
            cx, cy = (b[:, 0] + b[:, 2]) / 2, (b[:, 1] + b[:, 3]) / 2
            raak = np.flatnonzero((cx >= kader[0]) & (cx < kader[2]) & (cy >= kader[1]) & (cy < kader[3]))
            for i, r in zip(raak, t.take(raak).to_pylist()):
                uit += self._een(r, geo[i], cel)
        return uit

    def _groep(self, net, f, streek, g, namen, plek, kader):
        """Eén stuk van een streekbestand: (tabel, vormen, grenzen), met alleen de gebouwen in de vakjes van `straks`. Twee
        draden die hetzelfde stuk willen, wachten op elkaar; verschillende stukken komen tegelijk binnen."""
        import shapely

        with self.slot:
            slot = self.sloten.setdefault((streek, g), threading.Lock())
        with slot:
            if (streek, g) in self.stuk:
                return self.stuk[streek, g]
            with self.slot:
                vrij = self.lezers.setdefault(streek, [])
                lezer = vrij.pop() if vrij else None
            lezer = lezer or self._lezer(net, streek, f.metadata)
            t = lezer.read_row_group(g, columns=[*namen, *plek])
            with self.slot:
                vrij.append(lezer)
            wil = self.wil if self.wil is not None else np.array([kader])
            if plek:  # eerst grof op de meegeleverde grenzen; dat scheelt het uitpakken van alle vormen
                q = [np.asarray(_kolom(t, k), float) for k in plek]
                t = t.take(np.flatnonzero(_in_een((q[0] + q[2]) / 2, (q[1] + q[3]) / 2, wil, 5.0)))
            geo = shapely.from_wkb(t.column('geometry').to_numpy(zero_copy_only=False))
            b = shapely.bounds(geo).reshape(-1, 4)
            mee = np.flatnonzero(_in_een((b[:, 0] + b[:, 2]) / 2, (b[:, 1] + b[:, 3]) / 2, wil, 0.0))
            uit = t.take(mee).select([k for k in t.column_names if k in namen and k != 'geometry']), geo[mee], b[mee]
            if self.wil is not None:
                self.stuk[streek, g] = uit
            return uit

    def _lezer(self, net, streek, md=None):
        """Een eigen kijkje in het streekbestand; één kijkje kan maar één draad tegelijk bedienen."""
        import pyarrow.parquet as pq

        url = self.url.format(streek=streek)
        return pq.ParquetFile(net.fetch(url, None) if net.fetch else _Ver(net, url), pre_buffer=True, metadata=md)

    def _zoek(self, net, f, cel, lon, lat):
        """Welke stukken van het bestand raken dit vak? Een heel streekbestand is honderden megabytes. -> (nummers, kolommen,
        kolommen met de grenzen van een gebouw)"""
        kader = self._kader(cel)
        md = f.metadata
        kolom = {md.schema.column(i).path: i for i in range(md.num_columns)}
        vak = {
            k: next((i for p, i in kolom.items() if p.lower() in (f'bbox.{k}', k)), None)
            for k in ('xmin', 'ymin', 'xmax', 'ymax')
        }
        streek3 = kolom.get('region_id')
        eigen = self._streek(net, 3, 2024, lon, lat) if None in vak.values() and streek3 is not None else None
        groepen = []
        for g in range(md.num_row_groups):
            rg = md.row_group(g)

            def grens(i):
                st = rg.column(i).statistics
                return (st.min, st.max) if st is not None and st.has_min_max else None

            if None not in vak.values():
                q = {k: grens(i) for k, i in vak.items()}
                if all(q.values()):
                    if (
                        q['xmin'][0] > kader[2]
                        or q['xmax'][1] < kader[0]
                        or q['ymin'][0] > kader[3]
                        or q['ymax'][1] < kader[1]
                    ):
                        continue
            elif eigen:
                q = grens(streek3)
                if q and not str(q[0]) <= eigen <= str(q[1]):
                    continue
            groepen.append(g)
        zwaar = sum(md.row_group(g).total_byte_size for g in groepen)
        if None in vak.values() and zwaar > 1.5e9:
            raise ValueError('bestand zonder ligging per blok, te groot om helemaal te lezen')
        wil = ['id', 'subtype', 'subtype_confidence', 'height', 'height_source', 'height_confidence_lower']
        wil += [
            'height_confidence_upper',
            'floors',
            'floors_source',
            'construction_year',
            'geometry',
            'geometry_source',
        ]
        namen = [k for k in wil if any(p == k or p.startswith(k + '.') for p in kolom)]
        plek = (
            [md.schema.column(vak[k]).path for k in ('xmin', 'ymin', 'xmax', 'ymax')]
            if None not in vak.values()
            else []
        )
        return groepen, namen, plek

    def _een(self, r, geo, cel):
        """Eén gebouw in de gezamenlijke vorm. Een geschatte hoogte telt alleen als de schatting op 3 meter nauwkeurig
        is."""
        h, lagen = r.get('height'), r.get('floors')
        gok = lambda k: str(r.get(k) or '').startswith('est') or str(r.get(k) or '') in ('ml', 'predicted')
        if gok('height_source'):  # geschat: alleen gebruiken als de schatting scherp is
            a, b = r.get('height_confidence_lower'), r.get('height_confidence_upper')
            if a is None or b is None or b - a > 3.0:
                h = None
        if gok('floors_source') and h is None:
            lagen = None
        zeker = (r.get('subtype_confidence') if r.get('subtype_confidence') is not None else 1.0) > 0.7
        extra = dict(
            hoogte=round(float(h), 2) if h and 2.2 <= h <= 330 else None,
            lagen=round(float(lagen)) if lagen and 0.5 <= lagen < 80 else None,
            jaar=_jaar(r.get('construction_year')),
            soort=EU_SOORT.get(r.get('subtype')) if zeker else None,
        )
        delen = getattr(geo, 'geoms', [geo])
        rijen = [
            (i, np.array(p.exterior.coords)[:, :2])
            for i, p in enumerate(delen)
            if p is not None and p.geom_type == 'Polygon'
        ]
        return [b for i, q in rijen if (b := _omtrek(f"{r.get('id')}:{i}", self.naam, q, 3035, cel, **extra))]


class _Ver(io.RawIOBase):
    """Bestand op een server lezen alsof het lokaal staat: alleen de gevraagde stukken (HTTP range)."""

    def __init__(self, net, url):
        import httpx

        self.net, self.url, self.pos = net, url, 0
        self.client = httpx.Client(timeout=60, headers=UA, follow_redirects=True)
        r = self.client.get(url, headers={'Range': 'bytes=-65536'})
        r.raise_for_status()
        if r.status_code != 206:
            raise ValueError('server geeft geen stukken van een bestand')
        self.maat = int(r.headers['Content-Range'].rsplit('/', 1)[1])
        self.staart = (self.maat - len(r.content), r.content)

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def size(self):
        return self.maat

    def seek(self, d, wijze=0):
        self.pos = d + (0, self.pos, self.maat)[wijze]
        return self.pos

    def read(self, n=-1):
        """Leest het volgende stuk van een bestand op internet, alsof het op de eigen schijf staat."""
        n = self.maat - self.pos if n is None or n < 0 else min(n, self.maat - self.pos)
        if n <= 0:
            return b''
        s, data = self.staart
        if self.pos >= s:
            d = data[self.pos - s : self.pos - s + n]
        else:
            for poging in range(3):
                try:
                    r = self.client.get(self.url, headers={'Range': f'bytes={self.pos}-{self.pos + n - 1}'})
                    r.raise_for_status()
                    break
                except Exception:
                    if poging == 2:
                        raise
                    time.sleep(1 + poging)
            d = r.content
        self.pos += len(d)
        return d

    def readinto(self, b):
        d = self.read(len(b))
        b[: len(d)] = d
        return len(d)


def bronnen():
    """De automatische bronnen, op volgorde van voorkeur. proef = (lat, lon) voor de testknop."""
    return [
        DrieDBag(
            '3DBAG',
            'Nederland',
            [(3.2, 50.7, 7.3, 53.7)],
            '© 3DBAG by tudelft3d and 3DGI (CC BY 4.0)',
            (52.9930, 6.5620),
            'https://api.3dbag.nl/collections/pand/items',
        ),
        Tegels(
            'basemap.de',
            'Duitsland',
            [(5.8, 47.2, 15.1, 55.1)],
            '© basemap.de / BKG en de deelstaten, LoD2-DE',
            (52.1590, 8.0470),
            'https://sgx.geodatenzentrum.de/gdz_basemapde_3d_gebaeude/lod2_4326_null.json',
        ),
        Tegels(
            'swisstopo',
            'Zwitserland en Liechtenstein',
            [(5.9, 45.8, 10.5, 47.85)],
            '© swisstopo, swissBUILDINGS3D',
            (46.9480, 7.4470),
            'https://3d.geo.admin.ch/ch.swisstopo.swissbuildings3d.3d/v1/tileset.json',
        ),
        BdTopo(
            'BD TOPO',
            'Frankrijk',
            [(-5.2, 42.3, 8.25, 51.1), (8.5, 41.3, 9.6, 43.1)],
            '© IGN, BD TOPO (Licence Ouverte)',
            (45.0560, 6.0320),
            'https://data.geopf.fr/wfs/ows',
        ),
        Eubucco(
            'EUBUCCO',
            'EU, Noorwegen, Zwitserland en VK',
            [(-31.5, 27.5, 34.7, 71.3)],
            '© EUBUCCO v0.2 en bronhouders (ODbL)',
            (46.1520, 9.3310),
            'https://s3.eubucco.com/eubucco/v0.2/buildings/parquet/nuts_id={streek}/{streek}.parquet',
        ),
    ]


# --- langs de route --------------------------------------------------------------------------------------------------


def cellen(lat, lon, breed=BREED):
    """Vakjes (w, z, o, n) die binnen 'breed' meter van de route liggen, in rijvolgorde."""
    uit = {}
    dn = breed / M
    for a, b in zip(np.asarray(lat, float), np.asarray(lon, float)):
        de = dn / math.cos(math.radians(a))
        for p in (a - dn, a, a + dn):
            for q in (b - de, b, b + de):
                uit.setdefault((math.floor(p / CEL[0]), math.floor(q / CEL[1])))
    return [(j * CEL[1], i * CEL[0], (j + 1) * CEL[1], (i + 1) * CEL[0]) for i, j in uit]


def eigen_bestanden(map_, doel):
    """CityGML, CityJSON of zip die de gebruiker zelf in <bibliotheek>/gebouwen heeft gezet."""
    uit, meldingen = [], []
    if not map_ or not Path(map_).exists():
        return uit, meldingen

    def lees(naam, stroom):
        if naam.lower().endswith(('.gml', '.xml')):
            return lees_citygml(stroom, doel, Path(naam).stem)
        d = json.loads(stroom.read())
        if not isinstance(d, dict) or d.get('type') != 'CityJSON':
            return []
        epsg = crs_code(str((d.get('metadata') or {}).get('referenceSystem') or '').replace('/0/', ':')) or 28992
        return lees_cityjson(d['CityObjects'], d['vertices'], d.get('transform'), epsg, doel, Path(naam).stem)

    for p in sorted(Path(map_).rglob('*')):
        try:
            if p.suffix.lower() == '.zip':
                with zipfile.ZipFile(p) as z:
                    for n in z.namelist():
                        if n.lower().endswith(('.gml', '.xml', '.json')):
                            with z.open(n) as s:
                                uit += lees(n, s)
            elif p.suffix.lower() in ('.gml', '.xml', '.json'):
                with open(p, 'rb') as s:
                    uit += lees(p.name, s)
        except Exception as e:
            meldingen.append(f'{p.name}: {e}')
    return uit, meldingen


def verzamel(lat, lon, cache=None, net=None, map_=None, lijst=None, voortgang=None, stop=lambda: False):
    """Alle gebouwen langs de route -> (lijst, verslag). Een bron die hapert, houdt het bouwen nooit tegen."""
    net = net or Net()
    voortgang = voortgang or (lambda tekst, f: None)
    vakken = cellen(lat, lon)
    alles, verslag, gedekt = {}, {'bronnen': [], 'fouten': {}}, set()
    doel = (min(c[0] for c in vakken), min(c[1] for c in vakken), max(c[2] for c in vakken), max(c[3] for c in vakken))
    eigen, meldingen = eigen_bestanden(map_, doel)
    vakje = lambda b: (math.floor(b['o'][1] / CEL[0] + 1e-9), math.floor(b['o'][0] / CEL[1] + 1e-9))
    sleutel = lambda c: (round(c[1] / CEL[0]), round(c[0] / CEL[1]))
    if meldingen:
        verslag['fouten']['eigen bestanden'] = '; '.join(meldingen)[:300]
    if eigen:
        for b in eigen:
            alles[b['bron'], b['id']] = b
        telling = defaultdict(int)
        for b in eigen:
            telling[vakje(b)] += 1
        gedekt |= {k for k, n in telling.items() if n >= 3}
        verslag['bronnen'].append(dict(naam='eigen bestanden', land='', credit='', aantal=len(eigen), soort='dak'))
    for bron in lijst if lijst is not None else bronnen():
        doen = [c for c in vakken if bron.raakt(c) and sleutel(c) not in gedekt]
        if not doen or stop():
            continue
        fouten, weg, aantal, klaar, slot = [], [], 0, 0, threading.Lock()

        def pad_van(c, bron=bron):
            """Waar dit vakje van deze bron bewaard wordt."""
            naam = re.sub(r'\W', '', bron.naam)
            return (
                cache
                and Path(cache) / naam / f'{VERSIE_PER_BRON.get(bron.naam, VERSIE)}_{sleutel(c)[0]}_{sleutel(c)[1]}.gz'
            )

        if hasattr(bron, 'straks'):
            bron.straks([c for c in doen if not cache or not pad_van(c).exists()] or doen[:1])

        def een(c, bron=bron, fouten=fouten, weg=weg):
            if len(weg) >= 4 or len(fouten) >= 12 or stop():  # de dienst zelf doet het niet: niet blijven proberen
                return None
            pad = pad_van(c)
            if pad and pad.exists():
                try:
                    return json.loads(gzip.decompress(pad.read_bytes()))
                except (OSError, ValueError, EOFError):
                    pass
            try:
                r = bron.haal(net, c)
            except Exception as e:
                with slot:
                    fouten.append(uitleg(e))
                    if isinstance(e, OSError) or type(e).__module__.startswith('httpx'):
                        weg.append(1)
                return None
            if pad:
                config.bewaar_heel(pad, gzip.compress(json.dumps(r, separators=(',', ':')).encode(), 5))
            return r

        with ThreadPoolExecutor(4) as ex:
            for c, r in zip(doen, ex.map(een, doen)):
                klaar += 1
                voortgang(f'Gebouwen ophalen: {bron.naam} ({klaar}/{len(doen)})', klaar / len(doen))
                for b in r or []:
                    if (bron.naam, b['id']) not in alles:
                        alles[bron.naam, b['id']] = b
                        aantal += 1
                if r and len(r) >= 3:
                    gedekt.add(sleutel(c))
        if fouten:
            verslag['fouten'][bron.naam] = f'{len(fouten)} keer mislukt, eerst: {fouten[0]}'
            print(f'Gebouwen: {bron.naam} haperde ({fouten[0]}); wat ontbreekt komt uit de volgende bron.')
        if aantal:
            verslag['bronnen'].append(
                dict(naam=bron.naam, land=bron.land, credit=bron.credit, aantal=aantal, soort=bron.soort)
            )
    return list(alles.values()), verslag


def proef(net=None):
    """Testknop: vraag elke bron om één vakje en vertel wat er terugkomt."""
    net = net or Net()

    def een(b):
        la, lo = b.proef
        cel = cellen([la], [lo], 1)[0]
        t = time.time()
        try:
            r = b.haal(net, cel)
            uit = dict(ok=len(r) > 0, aantal=len(r), melding='' if r else 'antwoordt, maar geeft hier geen gebouwen')
        except Exception as e:
            uit = dict(ok=False, aantal=0, melding=uitleg(e))
        return dict(naam=b.naam, land=b.land, soort=b.soort, seconden=round(time.time() - t, 1), **uit)

    with ThreadPoolExecutor(5) as ex:
        return list(ex.map(een, bronnen()))
