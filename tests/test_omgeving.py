"""Water, bruggen, spoor, voorwerpen (app3d/omgeving.py) en de bewegende figuren (web3d/packs/leven).
Draaien: python -m tests.test_omgeving"""

import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np

from app3d import omgeving
from app3d.kaart import read_glb
from europa import marktdorp

ROOT = Path(__file__).resolve().parents[1]


def test_voorwerp():
    v = omgeving.voorwerp
    assert v({'historic': 'memorial', 'memorial': 'statue'}) == 'standbeeld'
    assert v({'historic': 'memorial', 'memorial': 'stolperstein'}) is None  # struikelsteen is geen beeld
    assert v({'tourism': 'artwork', 'artwork_type': 'mural'}) is None
    assert v({'historic': 'archaeological_site', 'site_type': 'megalith'}) == 'hunebed'
    assert v({'historic': 'archaeological_site', 'name': 'Hunebed D27'}) == 'hunebed'
    assert v({'historic': 'archaeological_site', 'site_type': 'tumulus'}) is None
    assert v({'man_made': 'tower', 'tower:type': 'observation'}) == 'uitkijktoren'
    assert v({'man_made': 'tower', 'tower:type': 'bell_tower'}) is None
    assert v({'highway': 'bus_stop', 'shelter': 'yes'}) == 'bushokje' and v({'highway': 'bus_stop'}) is None
    assert v({'tourism': 'information', 'information': 'guidepost'}) == 'wegwijzer'


def test_spoor_aan_elkaar():
    a, b, c = np.array([[0, 0], [50, 0]]), np.array([[100, 1], [50, 0]]), np.array([[50, 0], [50, 90]])
    k = omgeving._ketens([(a, {}), (b, {}), (c, {})])
    assert sorted(len(p) for p, _ in k) == [2, 3]  # rechtdoor aan elkaar, de haakse lijn blijft los


def geo(P):
    return [{'lat': q[1], 'lon': q[0]} for q in P]


def test_waterpeil():
    xs, zs = np.arange(-100, 101, 5.0), np.arange(-100, 101, 5.0)
    els = [
        {
            'type': 'way',
            'id': 1,
            'tags': {'natural': 'water', 'water': 'canal'},
            'geometry': geo([(-90, -12), (90, -12), (90, 12), (-90, 12), (-90, -12)]),
        }
    ]
    route = np.stack([np.zeros(91), np.arange(-90, 91, 2.0)], 1)  # dwars over het kanaal
    midden = (20, 20)  # rasterpunt onder de weg, midden in het kanaal
    for brug in (False, True):
        om = omgeving.Omgeving(els, lambda la, lo: (np.asarray(lo, float), np.asarray(la, float)))
        H = np.zeros((41, 41), np.float32)
        C = np.zeros((41, 41, 3))
        op_brug = np.full(91, brug)
        nat = om.water(H, C, xs, zs, route, np.full(91, 3.0), op_brug)
        assert om.peilen and all(abs(p + 0.55) < 0.01 for _, p in om.peilen)
        assert nat[midden] == brug  # zonder brug blijft er een dam onder de weg, met brug loopt het water door
        assert H[20, 5] < -1 and H[0, 5] == 0 and not om.kades
    # huizen aan het water: dan komt er een kademuur, en blijft de grond op hoogte
    om = omgeving.Omgeving(els, lambda la, lo: (np.asarray(lo, float), np.asarray(la, float)))
    H = np.zeros((41, 41), np.float32)
    rij = [np.array([[x, 16], [x + 8, 16], [x + 8, 26], [x, 26], [x, 16]], float) for x in range(-80, 80, 10)]
    om.water(H, np.zeros((41, 41, 3)), xs, zs, route, np.full(91, 3.0), np.zeros(91, bool), huizen=rij)
    assert om.kades and all(p < -1 for _, p in om.kade()) and H.min() == 0
    # een beek die 20 m daalt is geen vlak water
    om = omgeving.Omgeving(els, lambda la, lo: (np.asarray(lo, float), np.asarray(la, float)))
    H = np.repeat(np.linspace(0, 40, 41, dtype=np.float32)[None], 41, 0)
    om.water(H, np.zeros((41, 41, 3)), xs, zs, route, np.full(91, 3.0), np.zeros(91, bool))
    assert not om.peilen


def test_modellen_bestaan():
    cat = {a['id'] for a in json.loads((ROOT / 'web3d/packs/europa/catalog.json').read_bytes())['assets']}
    bron = (ROOT / 'app3d/omgeving.py').read_text('utf-8')
    nodig = set(omgeving.VOORWERP.values()) | set(omgeving.TUIN) | {'tent', 'caravan', 'camper', 'sloep', 'roeiboot'}
    nodig |= {'uitkijktoren', 'hunebed', 'bushokje', 'wegwijzer', 'terras_bezet', 'terras_parasol_bezet', 'kas'}
    nodig |= set(re.findall(r"(?:direct|zet)\(\s*'(\w+)'", bron))
    assert not nodig - cat, nodig - cat
    # figuren: elk deel dat leven.js wil bewegen zit in het model
    pak = ROOT / 'web3d/packs/leven'
    delen = {
        'loper': {'lijf', 'dij', 'scheen', 'arm'},
        'hond': {'lijf', 'poot'},
        'fietser': {'lijf', 'dij', 'scheen', 'crank', 'wiel'},
        'voertuig': {'lijf'},  # alleen de trekker; de andere voertuigen staan in voertuigen.json
        'trein': {'lijf'},
    }
    soorten = json.loads((pak / 'soorten.json').read_text('utf-8'))
    for naam, s in soorten.items():
        assert set(read_glb(pak / f'{naam}.glb')) == delen[s['soort']], naam
    wagens = json.loads((pak / 'voertuigen.json').read_text('utf-8'))
    js = (ROOT / 'web3d/leven.js').read_text('utf-8')
    for naam in re.findall(r"'((?:fiets|racer|hond|trein|bak|lijn|vracht|bestel|trekker)_?\w+)'", js):
        assert naam in {**soorten, **wagens} or naam in ('fietser', 'hond'), naam
    vormen = set(read_glb(pak / 'voertuigen.glb'))
    assert not {k + v for k in wagens for v in ('', '_ver')} - vormen
    for s in wagens.values():
        assert len(s['wiel']) == 4 and max(abs(x) for x, _, _ in s['wiel']) < s['B'] / 2


def test_wereld():
    from shapely import contains_xy
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    with tempfile.TemporaryDirectory() as tmp:
        marktdorp.bouw(Path(tmp))
        w = json.loads((Path(tmp) / 'world/world.json').read_text('utf-8'))
        inst, water = {}, []
        for t in w['tiles']:
            for k, v in json.loads((Path(tmp) / f'world/tiles/{t["id"]}.json').read_text('utf-8')).items():
                inst.setdefault(k, []).extend(v)
            for P, _, i in read_glb(Path(tmp) / f'world/tiles/{t["id"]}.glb').get('water', []):
                water.append(np.asarray(P).reshape(-1, 3) if i is None else np.asarray(P)[np.asarray(i).ravel()])
    W = np.concatenate(water).reshape(-1, 3, 3)
    assert np.ptp(W[:, :, 1], axis=1).max() < 1e-3  # waterpas
    # het water is iets ruimer getekend dan de oever
    nat = unary_union([Polygon(d).buffer(0.01) for d in W[:, :, [0, 2]]]).buffer(-1.2)
    for k in ('eu_sloep', 'eu_zwaan', 'eu_eend'):
        a = np.array([r[:3] for r in inst[k]])
        assert contains_xy(nat.buffer(1.5), a[:, 0], a[:, 2]).all(), k
        assert np.abs(a[:, 1][:, None] - np.unique(W[:, :, 1].round(3))[None]).min(1).max() < 0.02, k
    for k in ('tree', 'eu_oak', 'eu_koe', 'eu_tent', 'eu_caravan'):
        a = np.array([[r[0], r[2]] for r in inst.get(k, [])]).reshape(-1, 2)
        assert not contains_xy(nat.buffer(-1), a[:, 0], a[:, 1]).any(), k
    R = np.stack([w['route']['x'], w['route']['z']], 1)
    halve = np.array(w['road']['width']) / 2

    def van_weg(r):
        d = np.hypot(*(R - [r[0], r[2]]).T)
        i = int(d.argmin())
        return float(d[i]) - halve[min(i // 10, len(halve) - 1)]

    # geen losse rails op de weg, wel een vloer op de overweg
    assert min(van_weg(r) for r in inst['eu_spoor']) > 2 and len(inst['eu_overwegvloer']) >= 2
    assert len(inst['eu_overweg']) == 2 and all(van_weg(r) > 0.5 for r in inst['eu_overweg'])
    lijn = w['spoor'][0]
    assert len(lijn['p']) > 30 and len(lijn['over']) == 1
    for k in (
        'hunebed',
        'fontein',
        'standbeeld',
        'grafstenen',
        'voetbaldoel',
        'tennisnet',
        'marktkraam',
        'kas',
        'caravan',
    ):
        assert inst.get('eu_' + k), k
        assert k == 'kas' or all(van_weg(r) > 0.3 for r in inst['eu_' + k]), k


if __name__ == '__main__':
    for naam, f in list(globals().items()):
        if naam.startswith('test_'):
            f()
            print('OK', naam)
