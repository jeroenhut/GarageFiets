"""Offline controle van modelkeuze, maatwerk, geometrie en de losse export."""

import json
import struct
import tempfile
from pathlib import Path

import numpy as np

from app3d import bouwboek as boek, buildings, europa, gevels, kappen, tuinen
from app3d.catalogus import PACK
from tools.bouwboek import exporteer, pand, varianten


def keuze(
    b='house',
    zone='laagland',
    jaar=1932,
    nr=7,
    plek=(30, 11),
    buren=32,
    vast=False,
    opp=100,
    functie=None,
    vorm=None,
    **extra,
):
    t = {'building': b, **extra}
    return boek.kies(t, zone, plek, nr, 'woning', functie, jaar, True, buren, vast, opp, 8, vorm)


def test_selectie():
    assert keuze('church').ontwerp.gebruik == 'kerk'
    assert keuze('cathedral').ontwerp.gebruik == 'kathedraal'
    assert keuze('chapel', opp=240).ontwerp.gebruik == 'kapel'
    assert keuze('yes', amenity='place_of_worship', religion='christian', opp=51).ontwerp.gebruik == 'kapel'
    assert keuze('mosque', amenity='place_of_worship', religion='muslim') is None
    assert keuze('greenhouse') is None and keuze(zone='onbekende_streek') is None
    assert keuze(zone='noords').ontwerp.streek == 'noords'
    for b, f in [
        ('barn', 'stal'),
        ('garage', 'garage'),
        ('farm', 'boerderij'),
        ('school', 'school'),
        ('apartments', 'flat'),
        ('retail', 'winkel'),
        ('hotel', 'hotel'),
        ('industrial', 'hal'),
        ('train_station', 'station'),
    ]:
        assert keuze(b).ontwerp.gebruik == f
    assert keuze('yes', functie='brandweer').ontwerp.gebruik == 'brandweer'
    assert keuze('yes', shop='supermarket').ontwerp.gebruik == 'supermarkt'
    assert keuze('yes', amenity='restaurant').ontwerp.gebruik == 'horeca'
    assert keuze(vast=True, jaar=1972, nr=1) == keuze(vast=True, jaar=1972, nr=88, plek=(37, 11))
    assert keuze(vast=True).ontwerp.gebruik == 'rij'
    assert keuze(jaar=1860).ontwerp.vanaf <= 1860
    assert keuze(jaar=2019).ontwerp.tot >= 2019
    assert keuze('bungalow', jaar=1975).lagen == 1
    assert keuze('house', zone='midden', jaar=1830, **{'building:architecture': 'fachwerk'}).ontwerp.gevel == 'vakwerk'
    for zone in boek.STREKEN:
        for i in range(24):
            b = keuze(zone=zone, nr=i, buren=4, jaar=1750 + 11 * i)
            assert b.ontwerp.streek in (zone, 'alle') and b.lagen <= 2
        assert len({keuze(zone=zone, nr=i, jaar=1931).code for i in range(30)}) >= 3


def test_bron():
    t = {
        'building:material': 'wood',
        'roof:material': 'slate',
        'roof:colour': '#112233',
        'roof:shape': 'mansard',
        'height': '16,5 m',
        'roof:height': '3.5',
        'building:levels': '4',
    }
    p = keuze(**t)
    assert p.dak == 'mansarde' and p.lagen == 4 and p.goot == 13 and p.stijging == 3.5
    assert p.code in {m.code for m in varianten()}
    st = boek.stijl(europa.style('laagland', 0, t, np.random.default_rng(42)), p, t, np.ones(3))
    assert (
        st['wall'] == 'eu_lariks'
        and st['roof'] == 'eu_lei'
        and np.allclose(st['roofcol'], [17 / 255, 34 / 255, 51 / 255])
    )
    assert keuze('house', height='11 m', **{'roof:shape': 'flat'}).goot == 11
    assert keuze('church', **{'roof:shape': 'gabled', 'height': '19'}).hoogte == 19
    assert keuze('house', height='onbekend', **{'building:levels': '3;4'}).goot > 0
    assert keuze('farm', **{'roof:shape': 'half-hipped'}).dak == 'wolf'
    assert keuze('yes', **{'roof:height': '0'}).dak == 'plat'


def test_kap():
    # Een gedraaide L-vorm. De oppervlakte van alle dakvlakken op de grond moet precies de L zijn.
    P = np.array([[-5, 7], [1, 7], [1, 2], [5, 2], [5, -7], [-5, -7]], float)
    box = np.array([[-5, 7], [5, 7], [5, -7], [-5, -7]], float)
    for hoek in (0.0, 0.723):
        c, s = np.cos(hoek), np.sin(hoek)
        draai = np.array([[c, -s], [s, c]])
        for kap in set(boek.KAP.values()):
            o = buildings.Out()
            p = boek.maak(boek.BOEK[0], 2, kap, False, 1900, 62, 10, {})
            st = boek.stijl(europa.style('laagland', 0, {}, np.random.default_rng(3)), p, {})
            assen = kappen.dak(o, P @ draai, box @ draai, p.goot, st, np.ones(3), False)
            assert assen
            opp = 0
            for mat, (pos, uv, col) in o.d.items():
                if mat not in (st['roof'], 'glass') or not pos:
                    continue
                q = np.array(pos).reshape(-1, 3, 3)
                omhoog = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])[:, 1]
                assert omhoog.min() > -1e-8
                opp += omhoog.sum() / 2
            assert np.isclose(opp, 120), (kap, hoek, opp)


def test_gevel():
    p = keuze('house', jaar=1990, **{'building:levels': '1'})
    rng = np.random.default_rng(22)
    st = boek.stijl(europa.style('laagland', 0, {}, rng), p, {})
    n = np.array([0.0, 1.0])
    for L in (5.0, 8.4, 12.0):
        x = tuinen.deur_plek(L, st)
        for gereserveerd in (False, True):
            o = buildings.Out()
            gevels.gevel(
                o,
                np.zeros(2),
                np.array([L, 0.0]),
                -0.2,
                p.goot,
                n,
                st,
                rng,
                detailed=True,
                door=True,
                street=True,
                puien=[(0, L)] if gereserveerd else (),
            )
            deur = o.d['door'][0]
            if gereserveerd:
                assert not deur and not o.d['glass'][0]
            else:
                assert np.isclose(np.mean(deur, axis=0)[0], x)


def test_modellen():
    modellen = list(varianten())
    assert len(modellen) == len({p.code for p in modellen}) >= 2000
    assert len({p.ontwerp.naam for p in modellen}) == len(boek.BOEK)
    assert set(o.gebruik for o in boek.BOEK) == set(boek.MATEN)
    bronnen = json.loads((PACK / 'textures/assets.json').read_text('utf8'))
    gezien = set()
    for p in modellen:
        o = p.ontwerp
        assert o.vanaf <= p.jaar <= o.tot and set(o.plek) <= set(boek.PLAATS)
        assert f'eu_{o.muur}' in bronnen and f'eu_{o.pan}' in bronnen
        if o.gevel in gezien:
            continue
        gezien.add(o.gevel)
        nabij, _ = pand(p)
        ver, _ = pand(p, False)
        assert sum(len(v[0]) for v in nabij.d.values()) > sum(len(v[0]) for v in ver.d.values())
        for mat, (pos, uv, col) in nabij.d.items():
            assert not mat.startswith('eu_') or mat in bronnen
            assert len(pos) == len(uv) == len(col) and len(pos) % 3 == 0
            assert all(np.isfinite(a).all() for a in (pos, uv, col))
    with tempfile.TemporaryDirectory() as tmp:
        pad = Path(tmp)
        info = exporteer((modellen[0], pad, PACK / 'textures'))
        b = (pad / info['bestand']).read_bytes()
        magic, versie, lengte, n = struct.unpack_from('<4sIII', b)
        assert magic == b'glTF' and versie == 2 and lengte == len(b)
        g = json.loads(b[20 : 20 + n])
        assert g['scenes'][0]['extras']['id'] == modellen[0].code
        assert g['images'] and all('bufferView' in img for img in g['images'])


def test_streekkleur():
    """De steen of pleister van bouwstijl.py wint van het ontwerp, een expliciet materiaal en vakwerk niet."""
    vrij = [o for o in boek.BOEK if o.streek == 'noordzee' and o.muur == 'klinker' and o.gebruik == 'vrij']
    vak = [o for o in boek.BOEK if o.gevel == 'vakwerk' and 'eu_' + o.muur in boek.STEEN]
    streek = dict(wall='eu_kalkwit', tint=np.array([0.9, 0.8, 0.6]))
    for o, tags, wacht in ((vrij[0], {}, True), (vrij[0], {'building:material': 'brick'}, False), (vak[0], {}, False)):
        plan = boek.maak(o, 1, 'zadel', False, 1960, 3, 8.0, tags)
        st = europa.style('noordzee', 0, tags, np.random.default_rng(3))
        st = boek.stijl(st, plan, tags, streek=streek)
        assert (st['tint'] is streek['tint']) == wacht, (o.naam, tags)


if __name__ == '__main__':
    for test in (test_selectie, test_bron, test_kap, test_gevel, test_modellen, test_streekkleur):
        test()
        print('OK', test.__name__)
