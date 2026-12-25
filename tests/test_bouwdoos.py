"""Offline integratietest voor de bouwdoos. python -m tests.test_bouwdoos"""

import json
from unittest.mock import patch
import tempfile
from pathlib import Path
from dataclasses import replace
import numpy as np
from app3d import bouwdelen, reling, straatdelen
from app3d.world import build_world
from tools.bouwboek import pand, varianten
from tools.kunstwerken import voorbeeld
from tests.test_bouwboek import keuze
from tests.test_world import demo_route, demo_osm, FakeDEM, way, ll


def test_onderdelen():
    assert not bouwdelen.kies(keuze("church"), "laagland", 91, {})
    rij = keuze(vast=True, jaar=1958)
    resultaten = [bouwdelen.kies(rij, 'laagland', i, {}) for i in range(25)]
    assert len({r['roeden'] for r in resultaten}) == 1
    assert len({r['deurblad'] for r in resultaten}) >= 2
    assert bouwdelen.kies(replace(keuze(), gemeten=True), 'laagland', 88, {})['kap'] == 'basis'
    gezien = set()
    for i, p in enumerate(varianten()):
        o = p.ontwerp
        r = bouwdelen.kies(p, o.streek, i, {})
        if r:
            assert r == bouwdelen.kies(p, o.streek, i, {})
            assert bouwdelen.kies(p, o.streek, i, {'roof:solar': 'no'})['kap'] != 'panelen'
        if o.gevel in gezien:
            continue
        gezien.add(o.gevel)
        delen = {}
        pand(p, delen=delen, afwerking=r)
        assert any(k.startswith('gevel_') for k in delen) and any(k.startswith('dak') for k in delen)
        for out in delen.values():
            for xyz, uv, col in out.d.values():
                assert len(xyz) == len(uv) == len(col) and np.isfinite(xyz).all()


def test_kunstwerken():
    tag = {'bridge': 'yes', 'bridge:structure': 'truss'}
    wegen = [(np.array([[1.0, 0.0], [8.0, 0.0]]), tag)]
    assert reling.brugtype(wegen, [3, 0]) == 'vakwerk' and reling.brugtype(wegen, [3, 90]) == 'staal'
    assert reling.railtype({'material': 'wood'}) == 'hout'
    for k, soorten in [('brug', 'steen hout beton staal boog vakwerk'), ('vangrail', 'motor staal dubbel hout')]:
        for s in soorten.split():
            delen = voorbeeld(k, s)
            for m in delen:
                assert np.isfinite(m['pos']).all() and np.allclose(np.linalg.norm(m['nrm'], axis=1), 1)
                assert m['idx'].max() < len(m['pos'])
                if k == 'brug' and m['name'].startswith(('links', 'rechts')):
                    assert abs(m['pos'][:, 0]).min() > 2.55


@patch('app3d.landcover.sample', return_value=None)
def test_kaart(_=None):
    assert straatdelen.boom({'genus': 'Salix', 'pollarded': 'yes'}) == 'knotwilg'
    assert straatdelen.boom({'genus': 'Salix'}) is None
    assert straatdelen.bord({'traffic_sign': 'NL:B7'}) == 'stop'
    assert straatdelen.bord({'traffic_sign': 'NL:A1-30'}) is None
    assert straatdelen.herken('regulatory--yield--g1') == 'geef_voor'
    assert straatdelen.voorziening({'amenity': 'charging_station'}) is None
    assert straatdelen.voorziening({'amenity': 'drinking_water', 'access': 'private'}) is None
    els = demo_osm()
    for i, (x, t) in enumerate(
        [
            (102, {'traffic_sign': 'NL:B6'}),
            (102.4, {'traffic_sign': 'NL:B6'}),
            (134, {'amenity': 'bicycle_repair_station'}),
            (184, {'man_made': 'street_cabinet'}),
            (157, {'amenity': 'charging_station'}),
            (288, {'amenity': 'drinking_water'}),
        ]
    ):
        lat, lon = ll(x, 6.8)
        els.append(dict(type='node', id=11000 + i, tags=t, lat=lat, lon=lon))
    els.extend(
        [
            way({'barrier': 'fence', 'fence_type': 'wood'}, [(46, 16), (91, 16)]),
            way({'barrier': 'wall', 'material': 'brick'}, [(201, -8), (310, -8)]),
            way({'highway': 'tertiary', 'bridge': 'yes', 'bridge:structure': 'truss'}, [(500, 0), (560, 0)]),
            way({'barrier': 'guard_rail', 'material': 'wood'}, [(395, 9), (480, 9)]),
        ]
    )
    with tempfile.TemporaryDirectory() as tmp:
        pad = Path(tmp)
        stats = build_world(demo_route(), pad, dem=FakeDEM(), elements=els, use_library=False)
        assert stats['guardrails'] > 0
        inst = {}
        for g in (pad / 'tiles').glob('*.json'):
            for k, rows in json.loads(g.read_text('utf8')).items():
                inst.setdefault(k, []).extend(rows)
        assert len(inst.get('bd_bord_geef_voor', [])) == 1
        assert 'bd_sleutel' in inst and 'bd_wegkast' in inst and 'bd_dorpstap' in inst
        assert len(inst.get('eu_laadpaal', [])) == 1 and not inst.get('bd_laadpunt')
        assert any(row[7] == straatdelen.GRENZEN.index('metsel') for row in inst['wall'] if len(row) > 7)
        assert any(0 < row[7] < 5 for row in inst['fence'] if len(row) > 7)
        for k, r in inst.items():
            if k.startswith('bd_') or k in ('wall', 'fence'):
                for rij in r:
                    assert np.isfinite(rij).all()
        assert (
            sum(
                len(inst.get('bd_' + k, []))
                for k in ('wijklicht', 'dubbellamp', 'havenlicht', 'dijklicht', 'kegel', 'tuindorp')
            )
            >= 6
        )


if __name__ == "__main__":
    for proef in (test_onderdelen, test_kunstwerken, test_kaart):
        proef()
        print("OK", proef.__name__)
