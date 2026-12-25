"""Schattingen per streek (streken.py), rijen (rijen.py), borden en lantaarns (straatdelen.py). Zonder internet."""

from collections import Counter

import numpy as np
from shapely import box

from app3d import bouwboek, bouwstijl, europa, rijen, straatdelen, streken


def test_gegevens():
    d = streken.data()
    assert set(d['streken']) == set(europa.STYLES) and len(d['perioden']) == 6
    for z, s in d['streken'].items():
        assert all(sum(v) == 100 for v in s['jaar'].values()), z
        for t in s['dak'].values():
            assert all(abs(sum(p.values()) - 100) < 1 for p in t), z
        for p in s['muur']:
            assert abs(sum(v for *_, v in p) - 100) < 1, z
            assert {m for m, *_ in p} <= {o.muur for o in bouwboek.BOEK} | {'pleister', 'crepi'}, z


def test_jaar():
    """Een dorpskern is ouder dan een woonwijk; een bekend jaar en de buren gaan voor."""
    r = np.random.default_rng(1)
    med = lambda n, kern: np.median([streken.jaar('mediterraan', n, kern, r) for _ in range(400)])
    assert med(30, True) + 25 < med(60, False)
    assert streken.jaar('onbekend', 30, True, r) is None
    b = bouwstijl.Buurt(np.array([[0.0, 0], [20, 0], [900, 0]]), [{}, {'start_date': '1911'}, {'building': 'church'}])
    assert b.jaar([0, 0], {'start_date': '1650'}, 5, 'brits') == (1650, True)
    assert b.jaar([0, 0], {}, 5, 'brits') == (1911, False)
    assert b.jaar([700, 0], {}, 30, 'brits', 7) == b.jaar([700, 0], {}, 30, 'brits', 7)


def test_dak_en_muur():
    r = np.random.default_rng(2)
    plat = Counter(streken.dak('brits', 'vrij', 1890, r) for _ in range(500))
    assert plat['zadel'] > plat['plat'] and streken.dak('brits', 'school', 1890, r) is None
    assert streken.dak('brits', 'vrij', 1890, r, ('zadel',)) == 'zadel'
    # een straatje heeft een paar kleuren, de streek veel
    straat = {streken.muur('iberisch', 1900, 5, k) for k in range(60)}
    streek = {streken.muur('iberisch', 1900, k, k) for k in range(300)}
    assert len(straat) <= 4 and len(streek) > 8


def test_rijen():
    """Zes huizen op een rij, een garage tegen het laatste huis, een los huis en een haaks blok."""
    v = [box(i * 6, 0, i * 6 + 6, 10) for i in range(6)]
    v += [box(36, 2, 39, 7), box(80, 0, 90, 10), box(0, 10.1, 5, 12)]
    r = rijen.vind(v, list(range(100, 109)))
    assert r[0] and all(x is r[0] for x in r[:6]) and r[0]['aantal'] == 6
    assert r[6] is None and r[7] is None and r[8] is None
    plannen = [
        bouwboek.kies({'building': 'house'}, 'laagland', v[i].centroid.coords[0], i, 'woning', None, 1935, False, 20 + 9 * i,
                      True, v[i].area + 7 * i, 6, None, r[i])
        for i in range(6)
    ]  # fmt: skip
    assert len({(p.ontwerp.naam, p.dak, p.zaad) for p in plannen}) == 1


def test_borden():
    for tag, wacht in (
        ('NL:C1, OB uitgezonderd fietsers', ['verbod']),
        ('nl:c01,OB52', ['verbod']),
        ('NL:G11;J08', ['fiets', 'kruising']),
        ('NL:G12a', []),
        ('NL:Z999,OB52', []),
        ('DE:205,1000-32;DE:237', ['geef_voor', 'fiets']),
        ('LU:B,1', ['geef_voor']),
        ('DK:A41,1', ['bocht']),
        ('IT:II.37', ['stop']),
        ('CH:3.1', []),
        ('BG:В1', ['inrit']),
        ('give_way', ['geef_voor']),
    ):
        assert straatdelen.borden(tag) == wacht, tag
    assert straatdelen.bord({'traffic_sign': 'C1'}, lambda: 'NLD') == 'verbod'
    assert straatdelen.bord({'traffic_sign': 'C1'}, lambda: 'BEL') == 'inrit'
    assert straatdelen.bord({'highway': 'stop'}) == 'stop' and straatdelen.bord({'traffic_sign': 'none'}) is None


def test_lantaarns():
    route = np.stack([np.arange(0, 600, 2.0), np.zeros(300)], 1)
    n = len(route)
    x = route[:, 0]
    huizen = np.array([[150 + 12 * i, 15] for i in range(12)], float)
    zij = (np.array([[200.0, 0], [200, 90]]), {'highway': 'residential'})
    donker = (np.array([[250.0, 0], [250, 90]]), {'highway': 'residential', 'lit': 'no'})
    geef = lambda licht, kom, vast=(): straatdelen.lantaarnplekken(
        [zij, donker], route, np.full(n, 6.0), licht, kom, huizen, vast, [''] * n
    )
    uit = geef([None] * n, (x > 140) & (x < 300))
    op_route = [p for p in uit if abs(p[1]) < 5]
    assert op_route and all(140 <= p[0] <= 300 and abs(p[1]) > 3 for p in op_route)
    assert any(abs(p[0] - 200) < 5 and p[1] > 5 for p in uit) and not any(abs(p[0] - 250) < 6 and p[1] > 5 for p in uit)
    assert len(geef(['yes'] * n, np.zeros(n, bool))) > 12  # verlichte weg buiten de kom
    assert not [p for p in geef(['yes'] * n, x < 0, [(100.0, 4.0)]) if abs(p[0] - 100) < 40]  # de kaart gaat voor


if __name__ == '__main__':
    for t in (test_gegevens, test_jaar, test_dak_en_muur, test_rijen, test_borden, test_lantaarns):
        t()
        print('OK', t.__name__)
