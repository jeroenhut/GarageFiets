"""Sneller bouwen (15.11): de snelle wegen geven hetzelfde als de gewone. Zonder internet."""

import os
import sys
import tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cv2
import numpy as np
from scipy.spatial import cKDTree
from shapely import LineString, box, distance, points

from app3d import ploeg, straatvlak, velden
from app3d.grond import BEREIK, Grond, Weglijn
from app3d.ortho import Ortho


def kwadraat(kennis, a):
    return kennis["plus"] + a * a


def stuk(kennis, a):
    if os.getpid() != kennis:
        raise OSError("hulpproces doet het niet")
    return a


def test_ploeg():
    taken = [(i,) for i in range(20)]
    goed = [3 + i * i for i in range(20)]
    for n in ("1", "2"):
        with mock.patch.dict(os.environ, GF_PLOEG=n), ploeg.Ploeg() as p:
            assert list(p.verdeel(kwadraat, {"plus": 3}, taken)) == goed
            assert list(p.verdeel(kwadraat, {"plus": 0}, taken)) == [i * i for i in range(20)], "nieuwe kennis"
            assert (p.pool is not None) == (n == "2")
    # werken de hulpprocessen niet, dan doet het hoofdprogramma alles zelf
    with mock.patch.dict(os.environ, GF_PLOEG="2"), ploeg.Ploeg() as p:
        assert list(p.verdeel(stuk, os.getpid(), taken)) == list(range(20)) and p.kapot


def test_verdelen_en_afstand():
    t = np.linspace(0, 40, 3000)
    weg = LineString(np.stack([t * 60, 300 * np.sin(t)], 1)).buffer(3)
    vakken = {
        (i, j): (i * 250 - 12, j * 250 - 12, i * 250 + 262, j * 250 + 262) for i in range(-1, 11) for j in range(-2, 2)
    }
    deel = straatvlak.verdeel(weg, vakken)
    for k, v in vakken.items():
        assert deel.get(k, box(0, 0, 0, 0)).symmetric_difference(weg.intersection(box(*v))).area < 1e-6, k
    P = np.random.default_rng(1).uniform((0, -310), (2400, 310), (4000, 2))
    assert np.allclose(straatvlak.afstand(P, weg, 2.0), np.minimum(2.0, distance(points(P), weg)), atol=1e-9)


def test_los_punt():
    rng = np.random.default_rng(2)
    H = rng.uniform(0, 9, (80, 90))
    rx, rz = np.linspace(40, 400, 721), np.full(721, 200.0)
    g = Grond(0.0, 0.0, 5.0, H, Weglijn(rx, rz, np.full(721, 5.0), np.full(721, 6.0), cKDTree(np.stack([rx, rz], 1))))
    P = rng.uniform((-10, -10), (460, 410), (3000, 2))
    alles, los = g.y(P), np.array([g.y(p)[0] for p in P])
    assert np.allclose(alles, los, atol=1e-9)
    snel = sum(g._los(*p) is not None for p in P)
    assert 0.8 * len(P) < snel < len(P) and all(g._los(x, 200.0 + BEREIK) is None for x in (50.0, 399.0))


def test_luchtfotos_vooruit():
    beeld = cv2.imencode(".jpg", np.full((256, 256, 3), 90, np.uint8))[1].tobytes()
    vraag = []

    class Web:
        def get(self, url):
            vraag.append(url)
            r = mock.Mock(content=beeld, headers={})
            if len(vraag) == 2:  # één keer mis: later haalt render() hem alsnog op
                r.raise_for_status.side_effect = RuntimeError("503")
            return r

    with tempfile.TemporaryDirectory() as m:
        o = Ortho(Path(m))
        o.client = Web()
        o.vooruit([((50.80, 5.90), (50.802, 5.904)), ((50.80, 5.90), (50.802, 5.904))], 0.25).join(30)
        n = len(vraag)
        assert n > 20 and len(set(vraag)) == n, "elke foto één keer"
        la, lo = np.meshgrid(np.linspace(50.8001, 50.8019, 60), np.linspace(5.9001, 5.9039, 60), indexing="ij")
        assert o.render(la, lo, 0.25) is not None
        assert len(vraag) <= n + 1 and not [p for p in Path(m).rglob("*") if p.is_file() and p.suffix != ".jpg"]


def test_foto_per_rechthoek():
    """Een gewone wereldtegel gaat in rechthoeken door OpenCV. Dat moet beeldpunt voor beeldpunt gelijk zijn aan de algemene
    methode, die voor een raster met één afwijkend punt gebruikt wordt."""
    from app3d.world import Frame

    def fetch(src, z, x, y):
        return np.random.default_rng((z, x, y)).integers(0, 230, (256, 256, 3), dtype=np.uint8)

    for lat0, lon0 in ((52.16, 8.05), (28.3, -16.6), (69.6, 18.9), (-33.9, 18.4)):
        g = (np.arange(1024) + 0.5) / 1024 * 250.0
        la, lo = Frame(lat0, lon0).latlon(*np.meshgrid(1250.0 + g, -750.0 + g))
        snel = Ortho(None, fetch).render(la, lo, 250 / 1024)
        scheef = lo.copy()
        scheef[0, 0] += 1e-13
        gewoon = Ortho(None, fetch).render(la, scheef, 250 / 1024)
        assert snel.shape == (1024, 1024, 3) and np.array_equal(snel, gewoon), (lat0, lon0)


def test_foto_over_de_grens():
    """Voorbij de landsgrens geeft de Nederlandse bron witte foto's. Daar komt de volgende bron, ook als een foto half leeg is."""
    from app3d import ortho as O

    vraag = []

    def fetch(src, z, x, y):
        vraag.append(src[0])
        t = np.full((256, 256, 3), 90 if src[0] == "pdok" else 120, np.uint8)
        if src[0] == "pdok":
            grens = 5.8 if z else 0
            lon = (x + (np.arange(256) + 0.5) / 256) / 2**z * 360 - 180
            t[:, lon < grens] = 254
        return t

    o = O.Ortho(None, fetch)
    la, lo = np.meshgrid(np.linspace(50.9, 50.96, 300), np.linspace(5.75, 5.85, 300), indexing="ij")
    beeld = o.render(la, lo, 10.0)
    assert beeld.max() < 130, "geen wit meer"
    assert (beeld[:, 170:] == 90).all() and (beeld[:, :130] == 120).all() and o.last_src in ("pdok", "ign", "bing")
    # ver over de grens vragen we de lege bron niet steeds opnieuw
    vraag.clear()
    la, lo = np.meshgrid(np.linspace(50.90, 50.91, 200), np.linspace(5.60, 5.62, 200), indexing="ij")
    assert (o.render(la, lo, 1.0) == 120).all() and vraag.count("pdok") < 0.5 * len(vraag) and o.last_src != "pdok"
    dak = np.full((256, 256, 3), 100, np.uint8)
    dak[100:112, 100:112] = 255
    assert not O.leeg(dak).any(), "een wit dak is geen gat"


def test_akkerrand():
    """Langs een schuine weg staan de voorste akkervakken op een rechte lijn, even ver van de weg."""
    n, cel = 61, 5.0
    xs = zs = np.arange(n) * cel
    X, Z = np.meshgrid(xs, zs)
    r = np.linspace(-20, 320, 1000)
    rx, rz = r, 0.4 * r + 60
    dist = cKDTree(np.stack([rx, rz], 1)).query(np.stack([X.ravel(), Z.ravel()], 1))[0].reshape(X.shape)
    p = velden.Parcels.__new__(velden.Parcels)
    p.cats = ["", *velden.COLORS]
    p.idx = np.full((n, n), p.cats.index("wheat"))
    p.ix, p.angles = np.zeros((n, n), int), np.zeros(1)
    vak = {"inst": {}}
    N = np.dstack([np.zeros((n, n)), np.ones((n, n)), np.zeros((n, n))])
    route = rx, rz, np.full(1000, 3.0), np.zeros(1000, bool)
    p.populate(
        dist < 60, dist, np.full((n, n), 3.0), xs, zs, N, lambda x, z: np.zeros(np.shape(x)), lambda x, z: vak, route
    )
    q = np.array([v[:5] for v in vak["inst"]["eu_wheat"]])
    af = np.abs(q[:, 2] - 0.4 * q[:, 0] - 60) / np.hypot(1, 0.4)
    assert np.allclose(np.sort(af)[:80], 3.0 + velden.RIJEN[0], atol=0.02), np.sort(af)[:5]
    # en nergens een kaal gat tussen de rijen en de rest van de akker
    toets = np.array(
        [
            (x, 0.4 * x + 60 + s * (3 + d) * np.hypot(1, 0.4))
            for x in range(60, 240, 3)
            for s in (-1, 1)
            for d in (6, 9, 12, 15, 18)
        ]
    )
    toets = toets[(toets.min(1) > 20) & (toets.max(1) < 280)]
    assert cKDTree(q[:, [0, 2]]).query(toets)[0].max() < 4.6


if __name__ == "__main__":
    test_ploeg()
    test_verdelen_en_afstand()
    test_los_punt()
    test_luchtfotos_vooruit()
    test_foto_over_de_grens()
    test_akkerrand()
    print("snel bouwen: in orde")
