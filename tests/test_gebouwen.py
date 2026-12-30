"""Echte gebouwen: inlezen (app3d/gebouwdata.py) en aankleden (app3d/dakvorm.py). Zonder internet: de landelijke
diensten zijn nagebootst in tests/nephuizen.py. Draaien: python -m tests.test_gebouwen"""

import gzip
import io
import json
import sys
import tempfile
import types
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np

from app3d import dakvorm
from app3d import gebouwdata as gd
from app3d.world import Frame
from tests import nephuizen as nep

LON, LAT = 8.0470, 52.1590
CEL = gd.cellen([LAT], [LON], 1)[0]


def nok(g):
    return max(a * x + b * y + c for rs, (a, b, c) in g['v'] for x, y in rs[0])


def opp(g):
    from shapely import Polygon, unary_union

    return unary_union([Polygon(rs[0], rs[1:]) for rs, _ in g['v']]).area


def test_coordinaten():
    q = gd.llh_naar_ecef(np.array([6.5, -3.0]), np.array([53.0, 40.0]), np.array([12.0, 900.0]))
    lon, lat, h = gd.ecef_naar_llh(q)
    assert np.allclose(lon, [6.5, -3]) and np.allclose(lat, [53, 40]) and np.allclose(h, [12, 900], atol=1e-3)
    assert gd.crs_code('urn:adv:crs:ETRS89_UTM32*DE_DHHN2016_NH') == 25832
    assert gd.crs_code('urn:ogc:def:crs,crs:EPSG::2180,crs:EPSG::9651') == 2180
    assert gd.crs_code('https://www.opengis.net/def/crs/EPSG:0:7415'.replace(':0:', ':')) == 28992


def test_dakvlakken():
    for soort, n in (
        ('zadel', 2),
        ('schild', 4),
        ('plat', 1),
        ('lessenaar', 1),
        ('opbouw', 2),
        ('dakkapel', 3),
        ('L', 4),
    ):
        dak, rest = nep.huis(soort, hoek=0.4, plek=(12, -7), grond=31)
        for vorm in (dak + rest, [[t] for t in nep.driehoeken(dak + rest)]):  # nette vlakken en kale driehoeken
            v = gd.dakvlakken(vorm)
            assert len(v) == n, (soort, len(v))


def tegels(bestanden, **k):
    b = gd.Tegels('proef', 'x', [(5, 47, 15, 55)], '', (0, 0), 'https://x/lod2_4326_null.json')
    gevraagd = []

    def fetch(url, params):
        gevraagd.append(url)
        return next(v for e, v in bestanden.items() if url.endswith(e))

    return b.haal(gd.Net(fetch), CEL), gevraagd


def test_duitse_tegels():
    huizen = [nep.huis('schild', plek=(0, 0)), nep.huis('zadel', 11, 9, 4, 8.5, plek=(25, 4), hoek=0.5)]
    r, gevraagd = tegels(nep.tegelset(huizen, LON, LAT))
    assert len(r) == 2 and not any('t_2' in u for u in gevraagd)  # een tegel ver weg wordt niet geopend
    assert abs(nok(r[0]) - 7) < 0.05 and len(r[0]['v']) == 4 and abs(opp(r[0]) - 72) < 1
    assert abs(nok(r[1]) - 8.5) < 0.05 and len(r[1]['v']) == 2 and abs(opp(r[1]) - 99) < 1
    r, _ = tegels(nep.tegelset(huizen, LON, LAT, nummers=False))  # zonder nummers: per samenhangend stuk
    assert len(r) == 2 and abs(nok(r[1]) - 8.5) < 0.05


def test_zwitserse_tegels():
    """b3dm met RTC_CENTER, ingepakt met gzip, en met Draco-compressie."""
    dak, rest = nep.huis('L')
    e = gd.llh_naar_ecef(*nep.llh(nep.driehoeken(dak + rest).reshape(-1, 3), LON, LAT))
    m = e.mean(0)
    soorten = [False]
    try:
        import DracoPy  # noqa: F401

        soorten.append(True)
    except ImportError:
        print('   (DracoPy ontbreekt, dat deel overgeslagen)')
    for draco in soorten:
        d = nep.b3dm(nep.glb(nep.yop(e - m), draco=draco), m)
        vak = [*np.radians([LON - 0.001, LAT - 0.001, LON + 0.001, LAT + 0.001]), 0, 99]
        kind = {'boundingVolume': {'region': vak}, 'content': {'url': '1.b3dm'}}
        ts = {
            'root': {
                'boundingVolume': {'region': vak},
                'refine': 'REPLACE',
                'content': {'url': 'grof.b3dm'},
                'children': [kind],
            }
        }
        r, gevraagd = tegels({'null.json': gzip.compress(json.dumps(ts).encode()), '1.b3dm': gzip.compress(d)})
        assert not any('grof' in u for u in gevraagd)
        assert len(r) == 1 and abs(nok(r[0]) - 7) < 0.1, (draco, len(r))


def test_nederland():
    x0, y0 = (float(v[0]) for v in gd.omreken(4326, 28992, [6.562], [52.993]))
    x0, y0 = round(x0), round(y0)
    feats = [
        nep.cityjson_deel(f'NL.{i}', *nep.huis('zadel', plek=(i * 15, 0)), 0, 0, 12.5, oorspronkelijkbouwjaar=1930 + i)
        for i in range(3)
    ]
    feats.append(nep.cityjson_deel('NL.leeg', *nep.huis('plat'), 0, 0, 12.5, b3_dak_type='no points'))
    omzet = {'scale': [0.001] * 3, 'translate': [x0, y0, 12.5]}

    def fetch(url, p):
        assert p['bbox'].count(',') == 3 and abs(float(p['bbox'].split(',')[0]) - x0) < 700
        if p['offset'] < 1:  # zo doet de echte dienst het: geen fout, wel een lege lijst
            return json.dumps({'features': [], 'metadata': {}, 'numberMatched': 200}).encode()
        k = p['offset'] // 100
        return json.dumps(
            {'features': feats[k * 2 : k * 2 + 2], 'metadata': {'transform': omzet}, 'numberMatched': 200}
        ).encode()

    cel = gd.cellen([52.993], [6.562], 1)[0]
    r = gd.bronnen()[0].haal(gd.Net(fetch), cel)
    assert [g['id'] for g in r] == ['NL.0', 'NL.1', 'NL.2'] and r[1]['jaar'] == 1931
    assert abs(nok(r[0]) - 7) < 0.02 and abs(opp(r[0]) - 72) < 0.5


def test_dak_en_muur_los():
    """basemap.de: dak en muren hebben een eigen nummer, met hetzelfde gml_id. Het huis moet zijn muren houden."""
    import struct

    p = np.array([[0, 0, 0], [8, 0, 0], [8, 0, 3], [0, 0, 3], [0, 6, 3], [8, 6, 3], [8, 0, 3], [0, 0, 3]], '<f4')
    nr = np.array([1, 1, 1, 1, 0, 0, 0, 0], '<f4')
    f = np.array([0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7], '<u2')
    tekst, grens = b'HUIS1HUIS1roofwall', np.array([0, 5, 10], '<u4')
    delen = [p.tobytes(), nr.tobytes(), f.tobytes(), tekst + b'  ', grens.tobytes()]
    bv, buf = [], b''
    for d in delen:
        bv.append(dict(buffer=0, byteOffset=len(buf), byteLength=len(d)))
        buf += d
    js = dict(
        asset={'version': '2.0'},
        bufferViews=bv,
        accessors=[
            dict(bufferView=0, componentType=5126, count=8, type='VEC3'),
            dict(bufferView=1, componentType=5126, count=8, type='SCALAR'),
            dict(bufferView=2, componentType=5123, count=12, type='SCALAR'),
        ],
        meshes=[
            {
                'primitives': [
                    {
                        'attributes': {'POSITION': 0, '_FEATURE_ID_0': 1},
                        'indices': 2,
                        'extensions': {'EXT_mesh_features': {'featureIds': [{'attribute': 0, 'propertyTable': 0}]}},
                    }
                ]
            }
        ],
        nodes=[{'mesh': 0}],
        scenes=[{'nodes': [0]}],
        extensions={
            'EXT_structural_metadata': {
                'propertyTables': [{'count': 2, 'properties': {'gml_id': {'values': 3, 'stringOffsets': 4}}}]
            }
        },
    )
    j = json.dumps(js).encode()
    j += b' ' * (-len(j) % 4)
    buf += b'\0' * (-len(buf) % 4)
    glb = struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(buf))
    glb += struct.pack('<II', len(j), 0x4E4F534A) + j + struct.pack('<II', len(buf), 0x004E4942) + buf
    (_, _, n), *_ = gd.lees_glb(glb)[0]
    assert set(n.tolist()) == {0}, n


def test_kapotte_omtrek():
    """Een omtrek die zichzelf kruist mag de bouw niet stoppen."""
    from unittest.mock import patch as vervang

    from shapely import GEOSException, Polygon

    from app3d import dakvorm

    goed, strik = Polygon([(0, 0), (4, 0), (4, 4), (0, 4)]), Polygon([(0, 0), (4, 4), (4, 0), (0, 4)])
    assert 0 <= dakvorm.doorsnede(goed, strik) <= 16

    class Kapot:
        def intersection(self, q):
            raise GEOSException('side location conflict')

    with vervang('shapely.make_valid', side_effect=GEOSException('kapot')):
        assert dakvorm.doorsnede(Kapot(), goed) == 0.0


def test_citygml_uit_map():
    e, n = (round(float(v[0])) for v in gd.omreken(4326, 25832, [LON], [LAT]))
    with tempfile.TemporaryDirectory() as t:
        Path(t, 'stad.gml').write_bytes(nep.citygml(*nep.huis('dakkapel'), e, n, 88))
        Path(t, 'stuk.gml').write_bytes(b'<kapot')
        Path(t, 'hoogtes.geojson').write_text('{}')
        r, fout = gd.eigen_bestanden(t, (LON - 0.01, LAT - 0.01, LON + 0.01, LAT + 0.01))
    assert len(r) == 1 and len(fout) == 1 and r[0]['jaar'] == 1965 and len(r[0]['v']) == 3
    assert abs(nok(r[0]) - 7) < 0.02


def test_frankrijk():
    cel = gd.cellen([45.056], [6.032], 1)[0]
    x, y = (float(v[0]) for v in gd.omreken(4326, 2154, [6.032], [45.056]))
    ring = [[x, y], [x + 10, y], [x + 10, y + 8], [x, y + 8], [x, y]]
    p = dict(cleabs='B1', hauteur=5.2, altitude_minimale_sol=1200.0, altitude_maximale_toit=1209.1, nombre_d_etages=2)
    p.update(
        materiaux_des_murs='10', materiaux_de_la_toiture='20', date_d_apparition='1890-01-01', nature='Indifférenciée'
    )
    f = {'geometry': {'type': 'MultiPolygon', 'coordinates': [[ring]]}, 'properties': p}
    licht = {'geometry': f['geometry'], 'properties': {**p, 'construction_legere': True}}
    r = gd.bronnen()[3].haal(gd.Net(lambda u, q: json.dumps({'features': [f, licht]}).encode()), cel)
    assert len(r) == 1 and abs(r[0]['nok'] - 9.1) < 1e-6 and r[0]['muur'] == 'stone' and r[0]['dak'] == 'slate'
    t = dakvorm._hoogte_tags({'building': 'yes'}, r[0])
    assert t['height'] == '9.10' and t['roof:height'] == '3.90' and t['start_date'] == '1890'
    eigen = dakvorm._hoogte_tags({'building': 'yes', 'building:levels': '3'}, r[0])
    assert 'height' not in eigen  # wat in OSM staat, gaat voor


def test_europa():
    import pyarrow as pa
    import pyarrow.parquet as pq
    from shapely import box, to_wkb

    cel = gd.cellen([46.1500], [9.3335], 1)[0]
    x, y = (float(v[0]) for v in gd.omreken(4326, 3035, [9.3335], [46.1500]))
    vak = [box(x + i * 20, y, x + i * 20 + 10, y + 8) for i in range(4)] + [box(x + 9e4, y, x + 9e4 + 9, y + 9)] * 4
    rij = dict(
        id=[f'e{i}' for i in range(8)],
        subtype=['detached', 'apartment', 'industrial', 'terraced'] * 2,
        height=[8.0, 14.0, 9.0, 7.0] * 2,
        height_source=['gov-italy', 'estimated', 'estimated', 'osm'] * 2,
        height_confidence_lower=[None, 13.0, 4.0, None] * 2,
        height_confidence_upper=[None, 15.0, 14.0, None] * 2,
        floors=[2.0, 4.0, None, 2.0] * 2,
        construction_year=[1975, None, None, 2010] * 2,
        geometry=[to_wkb(b) for b in vak],
        bbox=[dict(zip(('xmin', 'ymin', 'xmax', 'ymax'), b.bounds)) for b in vak],
    )
    buf = io.BytesIO()
    pq.write_table(pa.table(rij), buf, row_group_size=4)
    streek = {'features': [{'properties': {'NUTS_ID': 'ITC4'}, 'geometry': box(8, 45, 11, 47).__geo_interface__}]}
    vraag = []

    def fetch(url, p):
        vraag.append(url)
        return json.dumps(streek).encode() if 'nuts/geojson' in url else io.BytesIO(buf.getvalue())

    r = gd.bronnen()[4].haal(gd.Net(fetch), cel)
    assert vraag[-1].endswith('nuts_id=ITC4/ITC4.parquet') and len(r) == 4
    per = {g['id']: g for g in r}
    assert per['e0:0']['hoogte'] == 8 and per['e0:0']['jaar'] == 1975 and per['e0:0']['soort'] == 'detached'
    assert per['e1:0']['hoogte'] == 14 and 'hoogte' not in per['e2:0']  # een ruwe schatting telt niet
    rg = np.array(per['e0:0']['r'])
    assert abs(np.ptp(rg[:, 0]) - 10) < 0.6 and abs(np.ptp(rg[:, 1]) - 8) < 0.8


def test_europa_elk_stuk_een_keer():
    """Een streek is één groot bestand in stukken, en buurvakjes hebben dezelfde stukken nodig. Tot 15.22.1 haalde elk vakje
    ze opnieuw op: 44% van de tijd in de nacht van 30 december 2026. De uitkomst moet gelijk blijven."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    from shapely import box, to_wkb

    lat, lon = np.linspace(46.10, 46.16, 30), np.linspace(9.30, 9.36, 30)
    vakken = gd.cellen(lat, lon)
    x, y = gd.omreken(4326, 3035, lon, lat)
    rng = np.random.default_rng(3)
    # 6000 huizen; de stukken liggen door elkaar heen, dus elk vakje raakt er veel
    px, py = rng.uniform(x.min() - 3e3, x.max() + 3e3, 6000), rng.uniform(y.min() - 3e3, y.max() + 3e3, 6000)
    vak = [box(a, b, a + 9, b + 7) for a, b in zip(px, py)]
    rij = dict(
        id=[f'h{i}' for i in range(6000)],
        subtype=['detached'] * 6000,
        height=[float(5 + i % 9) for i in range(6000)],
        height_source=['gov-italy'] * 6000,
        geometry=[to_wkb(b) for b in vak],
        bbox=[dict(zip(('xmin', 'ymin', 'xmax', 'ymax'), b.bounds)) for b in vak],
    )
    buf = io.BytesIO()
    pq.write_table(pa.table(rij), buf, row_group_size=500)  # 12 stukken
    streek = {'features': [{'properties': {'NUTS_ID': 'ITC4'}, 'geometry': box(8, 45, 11, 47).__geo_interface__}]}
    fetch = lambda url, p: json.dumps(streek).encode() if 'geojson' in url else io.BytesIO(buf.getvalue())
    gelezen, echt = [], pq.ParquetFile.read_row_group

    def lees(f, g, *a, **k):
        gelezen.append(g)
        return echt(f, g, *a, **k)

    los = {}
    for c in vakken:  # elk vakje apart, met een verse bron: zo hoort het
        for b in gd.bronnen()[4].haal(gd.Net(fetch), c):
            los.setdefault(b['id'], b)  # vakjes overlappen een beetje; het eerste telt, net als in verzamel
    with patch.object(pq.ParquetFile, 'read_row_group', lees), tempfile.TemporaryDirectory() as t:
        samen, verslag = gd.verzamel(lat, lon, net=gd.Net(fetch), lijst=[gd.bronnen()[4]], cache=t)
        assert not verslag['fouten'] and len(vakken) > 15, verslag
        assert sorted(gelezen) == list(range(12)), f'{len(gelezen)} keer gelezen voor {len(vakken)} vakjes'
        assert {b['id']: b for b in samen} == los and len(los) > 50
        gelezen.clear()
        gd.verzamel(lat, lon, net=gd.Net(fetch), lijst=[gd.bronnen()[4]], cache=t)
        assert not gelezen, 'de tweede keer komt alles van de schijf'


def test_druk():
    """Zegt een dienst dat het te snel gaat (429), dan wachten we zo lang als hij vraagt, in plaats van op te geven."""
    import httpx

    rij = [
        httpx.Response(429, headers={'Retry-After': '7'}),
        *[httpx.Response(429)] * 3,
        httpx.Response(200, content=b'ja'),
    ]
    net, wacht = gd.Net(), []
    net.client = types.SimpleNamespace(get=lambda url, **k: rij.pop(0))
    for r in rij:
        r.request = httpx.Request('GET', 'http://x')
    klok = [100.0]
    slaap = lambda s: (wacht.append(s), klok.__setitem__(0, klok[0] + s))
    with patch.object(gd.time, 'sleep', slaap), patch.object(gd.time, 'monotonic', lambda: klok[0]):
        assert net.get('http://x') == b'ja'
    wacht = [s for s in wacht if s]
    assert wacht[0] == 7 and 4 <= len(wacht) <= 5 and sum(wacht) < 90, wacht


class Kapot(gd.Bron):
    def haal(self, net, cel):
        raise OSError('server plat')


class Vast(gd.Bron):
    keer = 0

    def haal(self, net, cel):
        Vast.keer += 1
        return [g for g in self.lijst if cel[0] <= g['o'][0] < cel[2] and cel[1] <= g['o'][1] < cel[3]]


def maak(soort, plek, ident, **k):
    return nep.gebouw(nep.huis(soort, plek=plek, **k)[0], LON, LAT, ident)


def test_verzamel():
    vast = Vast('vast', 'x', [(5, 47, 15, 55)], '©', (0, 0))
    vast.lijst = [maak('zadel', (i * 14, 30), f'h{i}') for i in range(4)]
    kapot = Kapot('kapot', 'x', [(5, 47, 15, 55)], '', (0, 0))
    ver = Vast('ver weg', 'x', [(-5, 40, -4, 41)], '', (0, 0))
    with tempfile.TemporaryDirectory() as t:
        lat, lon = LAT + np.linspace(0, 0.002, 5), np.full(5, LON)
        r, v = gd.verzamel(lat, lon, cache=t, net=gd.Net(), lijst=[kapot, vast, ver])
        assert len(r) == 4 and 'server plat' in v['fouten']['kapot'] and [b['naam'] for b in v['bronnen']] == ['vast']
        n = Vast.keer
        r2, _ = gd.verzamel(lat, lon, cache=t, net=gd.Net(), lijst=[vast])
        assert len(r2) == 4 and Vast.keer == n  # tweede keer uit de cache


def test_samenvoegen():
    F = Frame(LAT, LON)
    blok = lambda x, y, b, d: np.array(
        [
            [x - b / 2, y - d / 2],
            [x + b / 2, y - d / 2],
            [x + b / 2, y + d / 2],
            [x - b / 2, y + d / 2],
            [x - b / 2, y - d / 2],
        ]
    )
    osm = [
        (blok(0.3, -30.2, 9, 8), {'building': 'house', 'name': 'Bakker'}, 1),  # z = -noord
        (blok(60, -30, 9, 8), {'building': 'yes'}, 2),
        (blok(90, -30, 12, 25), {'building': 'church'}, 3),
    ]
    echte = [maak('zadel', (0, 30), 'a'), maak('schild', (90, 30), 'kerk'), maak('plat', (150, 30), 'nieuw')]
    lon, lat, _ = nep.llh(
        np.array([[55.5, 26, 0], [64.5, 26, 0], [64.5, 34, 0], [55.5, 34, 0], [55.5, 26, 0]]), LON, LAT
    )
    echte.append(gd._omtrek('h', 'EUBUCCO', np.column_stack([lon, lat]), 4326, None, hoogte=7.5, jaar=1960))
    r, vormen, t = dakvorm.voeg_samen(osm, echte, F)
    assert t == dict(dak=2, hoogte=1, erbij=1) and len(r) == 4 and len(vormen) == 2
    per = {q[1].get('name') or q[1]['building'] + str(q[2]): q for q in r}
    assert per['Bakker'][1]['gf_vorm'] in vormen and per['church3'][1] == {'building': 'church'}
    assert per['yes2'][1]['height'] == '7.50' and per['yes2'][1]['start_date'] == '1960'


def test_vorm():
    F = Frame(LAT, LON)
    from app3d import europa

    st = europa.style('laagland', 0, {'building:material': 'brick', 'roof:material': 'tiles'}, np.random.default_rng(1))
    from app3d.buildings import facade

    for soort in ('zadel', 'schild', 'lessenaar', 'plat', 'opbouw', 'dakkapel', 'L'):
        v = dakvorm.Vorm.van(maak(soort, (0, 0), soort), F)
        assert len(v.delen) == 1 and abs(v.top() - (3 if soort == 'plat' else 7)) < 0.06, soort
        ring = v.ring
        teken = np.dot(ring[:, 0], np.roll(ring[:, 1], -1)) - np.dot(ring[:, 1], np.roll(ring[:, 0], -1))
        som = 0
        for a, b in zip(ring, np.roll(ring, -1, 0)):
            t = (b - a) / np.linalg.norm(b - a)
            n = np.array([t[1], -t[0]]) * np.sign(teken)
            for u0, u1, laag, lijn in v.gevels(a, b, n):
                assert laag > 2.8, (soort, laag)
                som += u1 - u0
        assert abs(som - v.delen[0].exterior.length) < 0.3, soort
        o = dakvorm.Out()
        rng = np.random.default_rng(3)
        dakvorm.binnenmuren(o, v, 0.0, st, rng, ver=False, facade=facade)
        dakvorm.dak(
            o,
            v,
            0.0,
            st,
            np.ones(3),
            np.ones(3),
            rng,
            breed=0.4,
            dicht=True,
            buur=lambda q: np.zeros(len(q), bool),
            zonnig=1.0,
        )
        dakmat = 'eu_zink' if soort in ('plat', 'opbouw') else 'eu_hollepan'
        p = np.array(o.d[dakmat][0])
        assert np.isfinite(p).all() and len(p) % 3 == 0
        if soort in ('zadel', 'schild', 'L', 'lessenaar'):  # overstek rondom, nok blijft op zijn plek
            assert 0.3 < p[:, 0].max() - ring[:, 0].max() < 0.5 and abs(p[:, 1].max() - 7.05) < (
                0.1 if soort != 'lessenaar' else 0.3
            )
            assert p[:, 1].min() < 2.99
        naast = dakvorm.Out()
        dakvorm.dak(
            naast, v, 0.0, st, np.ones(3), np.ones(3), rng, breed=0.4, dicht=False, buur=lambda q: np.ones(len(q), bool)
        )
        if soort == 'zadel':  # tussen twee buren: geen overstek
            assert np.array(naast.d[dakmat][0])[:, 0].max() - ring[:, 0].max() < 0.02


def test_rommel():
    """Gemeten daken vol splinters en punten die net niet passen (Bad Iburg, 13.2: 'unable to assign free hole' gooide
    een heel vakje weg). Alles moet er zonder fout doorheen, en een kapot gebouw kost alleen zichzelf."""
    from unittest.mock import patch

    from app3d import buildings, europa

    st = europa.style('laagland', 0, {'building:material': 'brick', 'roof:material': 'tiles'}, np.random.default_rng(1))
    rng = np.random.default_rng(1)
    for n in range(260):
        b, d, ruis = rng.uniform(4, 30), rng.uniform(4, 30), 10 ** rng.uniform(-4, -1.3)
        x, y = np.linspace(-b / 2, b / 2, rng.integers(2, 6)), np.linspace(-d / 2, d / 2, 2 * rng.integers(1, 4) + 1)
        x[1:-1] += rng.uniform(-0.4, 0.4, len(x) - 2)
        punt = lambda i, j: np.array([x[i], y[j], 6 + (d / 2 - abs(y[j])) * 0.8]) + rng.normal(0, ruis, 3)
        driehoeken = []
        for i in range(len(x) - 1):
            for j in range(len(y) - 1):
                a, bb, c, e = (i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)
                driehoeken += [[np.array([punt(*q) for q in f])] for f in ((a, bb, c), (a, c, e))]
        v = gd.dakvlakken(driehoeken, 0.0)
        assert v and all(p.is_valid for p, *_ in v)
        assert abs(sum(p.area for p, *_ in v) - b * d) < 0.15 * b * d + 1, n
        vorm = dakvorm.Vorm(v, 1980, 'x')
        for i in range(len(vorm.delen)):
            o, w = buildings.Out(), vorm.deel(i)
            if w.v and n % 5 == 0:
                dakvorm.binnenmuren(o, w, 0.0, st, rng, ver=False, facade=buildings.facade)
                dakvorm.kaal_dak(o, w, 0.0, st, np.ones(3))
    with patch.object(gd, 'dakvlakken', side_effect=RuntimeError('kapot')):
        ll = np.array([8.0, 8.0001, 8.0001]), np.array([52.0, 52.0, 52.0001])
        assert gd._gebouw('x', 'proef', *ll, np.array([5.0, 5, 5]), [[np.arange(3)]]) is None


def test_wereld():
    """Een dorp met alleen gemeten hoogtes (zoals in Italië of Spanje), en huizen die in OSM ontbreken."""
    from unittest.mock import patch

    from app.route import route_from_coords
    from app3d import far, landcover
    from app3d.world import build_world
    from europa import marktdorp as md

    els, xy, ll = md.elementen()
    huizen = [e for e in els if 'building' in e.get('tags', {}) and 'geometry' in e][:30]
    echte = []
    for i, e in enumerate(huizen):
        r = np.array([[q['lon'], q['lat']] for q in e['geometry']])
        extra = [dict(hoogte=8.5), dict(goot=5.0, nok=9.0, dak='slate'), dict(lagen=3, jaar=2015)][i % 3]
        echte.append(gd._omtrek(f'h{i}', 'EUBUCCO', r, 4326, None, **extra))
    kaal = [e for e in els if not any(e is h for h in huizen[:6])]
    dem = md.Vlak()
    punten = [ll(xy(s, 0)) for s in np.arange(0, 361, 5)]
    rt = route_from_coords([[p['lon'], p['lat'], float(dem.sample(p['lat'], p['lon']))] for p in punten], 'proef')
    with tempfile.TemporaryDirectory() as t, patch.object(landcover, 'sample', return_value=None):
        with patch.object(far, 'RADIUS', 3000.0):
            k = dict(dem=dem, side_samples=[], far_dem=None, use_library=False)
            voor = build_world(rt, Path(t, 'a'), elements=kaal, **k)
            na = build_world(rt, Path(t, 'b'), elements=kaal, gebouwen=echte, **k)
    assert na['echte_gebouwen']['erbij'] == 6 and na['echte_gebouwen']['hoogte'] >= 15, na['echte_gebouwen']
    assert na['buildings'] >= voor['buildings'] + 5


def main():
    for k, f in list(globals().items()):
        if k.startswith('test_') and callable(f):
            f()
            print('OK', k)


if __name__ == '__main__':
    main()
