"""Herkenbare gebouwen (app3d/functies.py) en de afspraken met de speler (web3d/puien.js).
Draaien: python -m tests.test_functies"""

import json
import math
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import httpx
import numpy as np

from app.route import route_from_coords
from app3d import functies, osm3d
from europa import marktdorp

ROOT = Path(__file__).resolve().parents[1]


def test_soort():
    s = functies.soort
    assert s({'shop': 'greengrocer'}) == 'groente'
    assert s({'amenity': 'pharmacy', 'shop': 'chemist'}) == 'drogist'  # winkelkenmerk gaat voor
    assert s({'amenity': 'pharmacy'}) == 'apotheek'
    assert s({'building': 'retail', 'shop': 'bakery;pastry'}) == 'bakker'
    assert s({'shop': 'iets_onbekends'}) == 'winkel'
    assert s({'shop': 'vacant'}) is None
    assert s({'building': 'house'}) is None
    assert s({'amenity': 'school', 'disused': 'yes'}) is None
    assert (
        functies.taal(52.9, 6.5) == 'nl' and functies.taal(52.16, 8.04) == 'de' and functies.taal(46.15, 9.33) == 'it'
    )


def blok(x, z, b=10, d=10):
    return np.array([(x, z), (x + b, z), (x + b, z + d), (x, z + d), (x, z)], float)


def geo(P):
    return [{'lat': q[1], 'lon': q[0]} for q in P]


def test_koppel():
    xz = lambda la, lo: (np.asarray(lo, float), np.asarray(la, float))
    punt = lambda i, x, z, **t: {'type': 'node', 'id': i, 'lat': z, 'lon': x, 'tags': t}
    els = [
        punt(1, 5, 5, shop='bakery', name='Van Dalen'),
        punt(2, 25, -4, shop='butcher'),  # 4 m voor de gevel
        punt(3, 60, -30, shop='books'),  # nergens bij
        punt(4, 45, 5, shop='optician'),
        {
            'type': 'way',
            'id': 9,
            'tags': {'amenity': 'school', 'name': 'De Kiezel'},
            'geometry': geo(blok(100, -5, 80, 40)),
        },
    ]
    huizen = [
        (blok(0, 0), {'building': 'yes'}, 1),
        (blok(20, 0), {'building': 'house'}, 2),
        (blok(40, 0), {'building': 'retail'}, 3),
        (blok(105, 0, 30, 14), {'building': 'yes'}, 4),
        (blok(145, 0, 12, 10), {'building': 'yes'}, 5),
        (blok(165, 0, 8, 5), {'building': 'garage'}, 6),
    ]
    w = functies.Functies(els, xz)
    u = w.koppel(huizen)
    assert [f[:2] for f in u[0]] == [('bakker', 'Van Dalen')]
    assert u[1][0][0] == 'slager'
    assert [f[0] for f in u[2]] == ['opticien'], u[2]  # het punt wint van 'retail'
    assert u[3][0][:2] == ('school', 'De Kiezel') and u[4][0][:2] == ('school', '')  # naam alleen op het grootste
    assert 5 not in u


def test_gevel_verdeelt():
    a, b = np.array([0.0, 0.0]), np.array([16.0, 0.0])
    rand = [(a, b, 16.0, np.array([0.0, -1.0]), True, 9.0)]
    fs = [
        ('kapper', '', np.array([13.0, 2.0])),
        ('bakker', '', np.array([2.0, 2.0])),
        ('boeken', '', np.array([8.0, 1.0])),
    ]
    uit = functies.gevel(rand, fs, 0)
    assert [u[1] for u in uit] == ['bakker', 'boeken', 'kapper']  # in volgorde langs de gevel
    assert uit[0][3] >= 0 and uit[-1][4] <= 16
    assert all(p[4] < q[3] for p, q in zip(uit, uit[1:]))  # geen overlap


def test_fietsstrook():
    f = functies.fietsstrook
    assert f({'cycleway': 'lane'}, True) == 3 and f({'cycleway:both': 'shared_lane'}, False) == 3
    assert f({'cycleway:right': 'lane'}, True) == 1 and f({'cycleway:right': 'lane'}, False) == 2
    assert f({'cycleway': 'track'}, True) == 0


def test_afspraken_met_speler():
    """Elke soort en elk model waar de bouwer naar verwijst bestaat ook echt aan de andere kant."""
    js = (ROOT / 'web3d/puien.js').read_text('utf-8')
    deel = lambda naam: js[js.index(f'const {naam} = {{') : js.index('\n};', js.index(f'const {naam} = {{'))]
    soorten = set(re.findall(r'^  (\w+): \{', deel('SOORT'), re.M))
    assert not set(functies.TABEL.values()) - soorten, set(functies.TABEL.values()) - soorten
    etalages = set(re.findall(r'^  (\w+)[:(]', deel('ETALAGE'), re.M))
    gebruikt = set(re.findall(r"\be: '(\w+)'", deel('SOORT')))
    assert not gebruikt - etalages, gebruikt - etalages
    cat = {a['id'] for a in json.loads((ROOT / 'web3d/packs/europa/catalog.json').read_bytes())['assets']}
    nodig = {m for v in functies.STOEP.values() for m, *_ in v} | set(functies.SPEEL) | set(functies.LOS.values())
    nodig |= {'schoolhek', 'tankluifel', 'hoogspanningsmast', 'koe', 'koe_bruin', 'schaap', 'paard'}
    assert not nodig - cat, nodig - cat
    for v in functies.SOORTEN['amenity'].values():
        for w in v.split():
            assert w in functies.QUERY


def test_oude_kaart_als_overpass_plat_ligt():
    """Een wereld opnieuw bouwen moet ook lukken met de kaart die er al was."""
    rt = route_from_coords([[6.7 + k * 1e-4, 52.4, 5.0] for k in range(40)], 'x')
    ander = json.dumps({'elements': [{'type': 'node', 'id': 1, 'lat': 52.4, 'lon': 6.7, 'tags': {'natural': 'tree'}}]})
    with tempfile.TemporaryDirectory() as tmp:
        cache = Path(tmp) / 'osm.json'
        goed = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, text=ander)))
        plat = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(504)))
        els = osm3d.fetch_corridor(rt, client=goed, cache=cache, sleep=lambda s: None)
        assert len(els) == 1
        # zelfde bestand, maar met de sleutel van de vorige versie
        r = rt.resample(120)
        import hashlib

        m = len(r.lat) // 2
        oud = hashlib.sha1(
            f"eu2|300|{round(rt.length, -1)}|{r.lat[0]:.4f},{r.lon[0]:.4f}|{r.lat[-1]:.4f},{r.lon[-1]:.4f}|"
            f"{r.lat[m]:.3f},{r.lon[m]:.3f}".encode()
        ).hexdigest()[:16]
        cache.write_text(json.dumps({'key': oud, 'elements': els}), 'utf-8')
        assert osm3d.fetch_corridor(rt, client=plat, cache=cache, sleep=lambda s: None) == els
        cache.unlink()
        try:
            osm3d.fetch_corridor(rt, client=plat, cache=cache, sleep=lambda s: None)
        except RuntimeError:
            pass
        else:
            raise AssertionError('zonder kaart moet de fout zichtbaar zijn')


def test_marktdorp():
    with tempfile.TemporaryDirectory() as tmp:
        st = marktdorp.bouw(Path(tmp))
        w = json.loads((Path(tmp) / 'world/world.json').read_text('utf-8'))
        R = np.stack([w['route']['x'], w['route']['z']], 1)
        half = np.repeat(np.array(w['road']['width']) / 2, 10)
        inst = {}
        for t in w['tiles']:
            for k, v in json.loads((Path(tmp) / f'world/tiles/{t["id"]}.json').read_text('utf-8')).items():
                inst.setdefault(k, []).extend(v)
    verwacht = {functies.TABEL[k, v] for k, v, _ in marktdorp.WINKELS}
    verwacht |= {'school', 'brandweer', 'politie', 'ziekenhuis', 'gemeentehuis', 'bibliotheek', 'hotel', 'supermarkt'}
    assert not verwacht - set(st['functies']), verwacht - set(st['functies'])
    for r in inst['pui']:
        assert len(r) == 10 and r[4] > 2 and 2 < r[5] <= 3.8 and r[8] == 'nl', r
    for k in (
        'eu_fruitstal',
        'eu_bloemenstal',
        'eu_terras_parasol',
        'eu_glijbaan',
        'eu_schoolhek',
        'eu_molen',
        'knoop',
        'kabel',
    ):
        assert inst.get(k), k
    # niets van de nieuwe spullen op het wegdek
    nieuw = {'eu_' + m for m in functies.KLEIN} | {'eu_' + m for m in functies.SPEEL}
    for k in nieuw & set(inst):
        for r in inst[k]:
            d = np.hypot(*(R - [r[0], r[2]]).T)
            i = int(d.argmin())
            assert d[i] > half[min(i, len(half) - 1)] + 0.3, (k, r, d[i])
    # fietsstrook alleen buiten het dorp, en dan aan beide kanten
    lane = w['road']['lane']
    assert set(lane[:35]) == {0} and set(lane[42:]) == {3} and w['road']['lane_red'] is True


def test_masten():
    """Aan elke hoogspanningskabel hangt aan beide kanten een mast (tot en met 15.4 ontbrak er soms een)."""
    with tempfile.TemporaryDirectory() as tmp:
        marktdorp.bouw(Path(tmp))
        inst = {}
        for f in Path(tmp).glob('world/tiles/*.json'):
            for k, v in json.loads(f.read_text('utf-8')).items():
                inst.setdefault(k, []).extend(v)
    masten = np.array([[r[0], r[2]] for r in inst['eu_hoogspanningsmast']])
    for x0, _, z0, x1, _, z1 in inst['kabel']:
        for p in ((x0, z0), (x1, z1)):
            assert np.hypot(*(masten - p).T).min() < 0.05, p


def test_bijzondere_gebouwen():
    """Elke eigen vorm uit bijzonder.py: driehoeken zonder gaten in de getallen, op de grond en niet belachelijk hoog."""
    import cv2

    from app3d import bijzonder, buildings

    rh = lambda b, d: np.array([[0, 0], [b, 0], [b, d], [0, d]], float)
    rond = lambda r: np.stack([r * np.cos(np.arange(20) * 0.3142), r * np.sin(np.arange(20) * 0.3142)], 1)
    for vorm, P, t in (
        ('overkapping', rh(6, 3), {'building': 'carport'}),
        ('overkapping', rh(16, 9), {'building': 'roof', 'amenity': 'fuel'}),
        ('tank', rond(8), {'building': 'silo'}),
        ('trafo', rh(3, 2.6), {'building': 'service'}),
        ('stacaravan', rh(10, 3.6), {'building': 'static_caravan'}),
        ('woonboot', rh(16, 5), {'building': 'houseboat'}),
        ('garagebox', rh(17, 6), {'building': 'garages'}),
        ('blokhut', rh(6, 5), {'building': 'cabin'}),
        ('bunker', rh(8, 6), {'building': 'bunker'}),
        ('tribune', rh(24, 7), {'building': 'grandstand'}),
        ('hooiberg', rh(6, 6), {'building': 'hay_barn'}),
        ('parkeergarage', rh(32, 18), {'building': 'parking'}),
        ('aanbouw', rh(16, 10), {'building': 'construction', 'building:levels': '3'}),
        ('moskee', rh(18, 14), {'building': 'mosque'}),
        ('schoorsteen', rond(1.6), {'building': 'chimney'}),
    ):
        area = 0.5 * abs(np.dot(P[:, 0], np.roll(P[:, 1], 1)) - np.dot(P[:, 1], np.roll(P[:, 0], 1)))
        assert bijzonder.soort(t, P, area, 5) == vorm, (t, bijzonder.soort(t, P, area, 5))
        o = buildings.Out()
        bijzonder.maak(vorm, o, t, P, 10.0, area, cv2.minAreaRect(P.astype(np.float32)), np.random.default_rng(1))
        V = np.concatenate([np.array(d[0]) for d in o.d.values() if len(d[0])])
        assert len(V) % 3 == 0 and len(V) >= 60 and np.isfinite(V).all(), vorm
        assert 8.9 < V[:, 1].min() < 10.6 and 12 < V[:, 1].max() < 70, (vorm, V[:, 1].min(), V[:, 1].max())
        uit = (V[:, [0, 2]] - P.mean(0)) / (np.ptp(P, 0) / 2 + 2.6)
        assert np.abs(uit).max() < 1.2, (vorm, 'steekt te ver uit')
    assert bijzonder.soort({'building': 'house'}, rh(9, 8), 72, 20) is None
    assert bijzonder.model({'building': 'windmill'}) and bijzonder.model({'building': 'house'}) is None


def test_weg_loopt_door_bij_start():
    """Achter het startpunt lag een gat van een paar meter gras in het asfalt (tot 12.14)."""
    from app3d.kaart import _tris, read_glb

    with tempfile.TemporaryDirectory() as tmp:
        marktdorp.bouw(Path(tmp))
        w = json.loads((Path(tmp) / 'world/world.json').read_text('utf-8'))
        T = []
        for t in w['tiles']:
            g = read_glb(Path(tmp) / f'world/tiles/{t["id"]}.glb')
            T += [P[_tris(P, i)][..., [0, 2]] for P, _, i in g.get('roads', [])]
    T = np.concatenate(T)
    x, z = w['route']['x'], w['route']['z']
    L = math.hypot(x[1] - x[0], z[1] - z[0])
    for s in (0.3, 1.0, 2.0, 3.0, 5.0, 9.0):
        p = np.array([x[0] - (x[1] - x[0]) / L * s, z[0] - (z[1] - z[0]) / L * s])
        a, b, c = T[:, 0], T[:, 1], T[:, 2]
        kr = lambda u, v: (v[:, 0] - u[:, 0]) * (p[1] - u[:, 1]) - (v[:, 1] - u[:, 1]) * (p[0] - u[:, 0])
        q = np.stack([kr(a, b), kr(b, c), kr(c, a)])
        assert ((q >= -1e-6).all(0) | (q <= 1e-6).all(0)).any(), f'geen asfalt {s} m achter de start'


if __name__ == '__main__':
    for naam, f in list(globals().items()):
        if naam.startswith('test_'):
            f()
            print('OK', naam)
