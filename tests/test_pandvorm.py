"""Hoogte en omtrek uit de kaart tot en met de gebouwde wereld, zonder netwerk."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
from shapely import Polygon
from app3d import bouwboek, buildings, dakvorm, europa, kappen, osm3d, pandvorm
from app3d.world import build_world, Frame
from tests.test_bouwboek import keuze
from tests.test_world import demo_route, FakeDEM, LAT0, LON0

F = Frame(LAT0, LON0)


def way(oid, p, **t):
    la, lo = F.latlon(*np.array(p).T)
    return dict(type='way', id=oid, tags=t, geometry=[dict(lat=float(a), lon=float(b)) for a, b in zip(la, lo)])


def vierkant(x, z, w, d):
    return [(x, z), (x + w, z), (x + w, z + d), (x, z + d), (x, z)]


def invoer():
    om = vierkant(85, 14, 24, 21)
    hof = vierkant(91, 21, 6, 6)
    leden = [
        dict(type='way', role=rol, ref=idx, geometry=way(idx, p)['geometry'])
        for rol, idx, p in [('outer', 60, om[:3]), ('outer', 61, om[2:][::-1]), ('inner', 62, hof)]
    ]
    relatie = dict(
        type='relation',
        id=40,
        tags={'type': 'multipolygon', 'building': 'apartments', 'height': '15.2 m', 'roof:shape': 'flat'},
        members=leden,
    )
    return [
        relatie,
        way(60, om[:3], building='yes'),
        way(41, vierkant(140, 12, 23, 10), building='school', height='12', **{'roof:shape': 'flat'}),
        way(42, vierkant(151, 12, 12, 10), height='5.4 m', **{'building:part': 'yes', 'roof:shape': 'flat'}),
        way(43, vierkant(210, 14, 10, 12), building='house', **{'building:levels': '3'}),
        way(
            44,
            vierkant(260, 15, 12, 8),
            building='apartments',
            height='14',
            min_height='6',
            **{'building:levels': '5', 'building:min_level': '2', 'roof:shape': 'flat'},
        ),
        way(
            45,
            [(310, 11), (327, 14), (327, 25), (320, 25), (320, 20), (310, 20), (310, 11)],
            building='house',
            height='9,1 m',
            **{'roof:height': '3.9m', 'roof:direction': 'NE'},
        ),
        way(46, vierkant(358, 17, 10, 9), building='house', height='7.50', **{'roof:shape': 'flat'}),
        way(47, vierkant(416, 17, 10, 9), building='house', height='4', **{'roof:shape': 'flat'}),
        way(48, vierkant(476, 17, 12, 9), building='house', **{'building:levels': '2', 'roof:levels': '1'}),
    ]


def bronnen():
    def vorm(x, id, **k):
        return dict(bron='meetbestand', id=id, o=[LON0, LAT0], r=vierkant(x, -26, 10, 9), **k)

    return [
        dict(bron='hoogtemeting', id='lagen', o=[LON0, LAT0], r=vierkant(210, -26, 10, 12), goot=8.5, nok=12.4),
        vorm(358, 'lager', hoogte=10),
        dict(bron='vlakmeting', id='dak', o=[LON0, LAT0], v=[[[vierkant(416, -26, 10, 9)], [0, 0.25, 15.5]]]),
        vorm(535, 'extra', hoogte=8.6),
    ]


def test_cache():
    route = demo_route()
    with TemporaryDirectory() as td, patch('app3d.osm3d.vraag', return_value=invoer()) as vraag:
        cache = Path(td) / 'osm.json'
        nieuw = osm3d.fetch_corridor(route, cache=cache)
        assert any('building:part' in el['tags'] for el in nieuw)
        opdracht = vraag.call_args.args[0]
        assert 'way["building:part"]' in opdracht and 'relation["building:part"]' in opdracht
        vraag.reset_mock()
        assert osm3d.fetch_corridor(route, cache=cache) == nieuw
        vraag.assert_not_called()


def test_maten():
    for veld, op in [('8,45 m', 8.45), ('835 cm', 8.35), ("10' 6\"", 3.2004), ('20 ft', 6.096), ('4m', 4)]:
        assert np.isclose(pandvorm.meters(veld), op)
    for ongeldig in ('', 'unknown', '14;9', 'NaN', None, '-4', '20 verdiepingen'):
        assert pandvorm.meters(ongeldig) is None
    t, voet = pandvorm.maatvoering({'building:height': '18', 'building:min_level': '2', 'building:levels': '6'})
    assert voet == 6 and t['height'] == '12' and t['building:levels'] == '4'
    p = keuze(height='8.5', **{'roof:height': '5.5 m', 'roof:shape': 'gabled'})
    assert p.goot == 3 and p.stijging == 5.5
    assert pandvorm.dakrichting({'roof:direction': 'NE'}) == 45
    assert pandvorm.dakrichting({'roof:direction': '180°'}) == 180


def test_kaartvorm():
    b = pandvorm.kaart(invoer(), F)
    assert len(b) == 9
    huis = {i: pandvorm.grondvlak(p, t) for p, t, i in b}
    assert abs(huis[40].area - 468) < 1e-6 and len(huis[40].interiors) == 1
    assert abs(huis[41].area + huis[42].area - 230) < 1e-6
    assert huis[41].intersection(huis[42]).area == 0
    assert len(huis[45].exterior.coords) == 7
    lijst, vormen, _ = pandvorm.verrijk(b, bronnen(), F, dakvorm)
    assert len(vormen) == 1
    per = {oid: t for _, t, oid in lijst}
    assert per[43]['building:levels'] == '3' and float(per[43]['height']) == 12.4
    assert float(per[46]['height']) == 7.5


def test_gestapeld():
    strook = vierkant(140, 12, 23, 10)
    toren = vierkant(140, 12, 10, 10)
    e = [
        way(701, strook, building='office', height='23'),
        way(702, strook, height='6', **{'building:part': 'yes', 'roof:shape': 'flat'}),
        way(703, toren, height='23', min_height='6', **{'building:part': 'yes', 'roof:shape': 'flat'}),
    ]
    delen = pandvorm.kaart(e, F)
    assert len(delen) == 2
    delen = {i: (pandvorm.grondvlak(p, t).area, pandvorm.interval(t)) for p, t, i in delen}
    assert np.isclose(delen[702][0], 230) and delen[702][1] == (0, 6)
    assert np.isclose(delen[703][0], 100) and delen[703][1] == (6, 23)


def test_kap_op_hof():
    pts = np.array([[-10, -9], [10, -9], [10, 9], [-10, 9]], float)
    hof = np.asarray(vierkant(-4, -5, 9, 10)[:-1], float)
    schuin = np.array([[-9, -9], [10, -7], [10, 4], [5, 4], [5, 9], [-10, 9]], float)
    for kap in {d for o in bouwboek.BOEK for d in o.daken}:
        for p in (pts, schuin):
            for richting in [None, 32.0]:
                tags = {'height': '13', 'roof:height': '4'}
                plan = bouwboek.maak(bouwboek.BOEK[0], 3, kap, False, 1900, 62, 18, tags)
                st = bouwboek.stijl(europa.style('laagland', 0, {}, np.random.default_rng(42)), plan, tags)
                out = buildings.Out()
                assen = kappen.dak(out, p, pts, plan.goot, st, np.ones(3), False, hoven=[hof], richting=richting)
                assert assen
                doel = Polygon(p, [hof])
                delen = []
                for mat, (pos, _, _) in out.d.items():
                    if mat not in (st['roof'], 'glass') or not pos:
                        continue
                    delen.extend(np.asarray(pos).reshape(-1, 3, 3))
                tri = np.array(delen)
                assert np.isclose(tri[:, :, 1].max(), 13), (kap, richting)
                vlakjes = [Polygon(q[:, [0, 2]]) for q in tri]
                assert np.isclose(sum(g.area for g in vlakjes), doel.area), (kap, richting)
                assert max(g.difference(doel).area for g in vlakjes) < 1e-6, (kap, richting)


def test_wereld():
    with TemporaryDirectory() as td, patch('app3d.landcover.sample', return_value=None):
        d = Path(td)
        build_world(demo_route(), d, dem=FakeDEM(), elements=invoer(), gebouwen=bronnen(), use_library=False)
        rows = json.loads((d / 'keuzes.json').read_text('utf8'))['buildings']
        per = {r['osm']: r for r in rows}
        assert len(rows) == 10, len(rows)

        def info(i):
            return per[i]['kaart']

        assert info(40)['hoven'] == 1 and info(40)['oppervlak_m2'] == 468
        assert info(41)['hoogte_m'] == 12 and info(42)['hoogte_m'] == 5.4
        assert info(43)['hoogte_m'] == 12.4 and info(43)['goot_m'] == 8.5 and per[43]['lagen'] == 3
        assert info(44)['hoogte_m'] == 14 and info(44)['voet_m'] == 6 and per[44]['lagen'] == 3
        assert info(45)['hoeken'] == 6 and info(45)['goot_m'] == 5.2 and info(45)['hoogte_m'] == 9.1
        assert info(46)['hoogte_m'] == 7.5
        assert info(48)['soort'] == 'verdiepingen' and np.isclose(info(48)['hoogte_m'] - info(48)['goot_m'], 2.55)
        assert any(r['kaart']['soort'] == 'dakvlakken' and np.isclose(r['kaart']['hoogte_m'], 11.25) for r in rows)
        assert any(r['kaart']['contourbron'] == 'meetbestand' and r['kaart']['hoogte_m'] == 8.6 for r in rows)
        assert all(r['kaart']['verplaatst_m'] == [0, 0] and 'terugval' not in r['kaart'] for r in rows)


if __name__ == '__main__':
    for test in (test_cache, test_maten, test_kaartvorm, test_gestapeld, test_kap_op_hof, test_wereld):
        test()
        print('OK', test.__name__)
