"""Het verre land (15.9), zonder internet: wat er staat, waar het staat en hoe het bestand in elkaar zit."""

import tempfile
from pathlib import Path

import numpy as np

from app3d import verteland
from app3d.buildings import Out


class Land:
    """Links van de route bos, rechts weiland, en een dorp op 1000 tot 1400 m."""

    def op(self, x, z):
        x, z = np.asarray(x), np.asarray(z)
        k = np.where(x < 0, 10, 30)
        return np.where((x > 1000) & (x < 1400) & (np.abs(z - 1000) < 250), 50, k).astype(np.uint8)


def test_buiten():
    rz = np.arange(0, 2000.0, 5)
    rx = np.zeros_like(rz)
    d = verteland.buiten(
        Land(), lambda x, z: np.full(np.shape(x), 50.0), rx, rz, "midden", lambda y: 0.3, np.random.default_rng(1)
    )
    assert d.shape[1] == 8 and np.isfinite(d).all()
    afstand = np.hypot(d[:, 1], np.maximum(np.maximum(-d[:, 3], d[:, 3] - rz[-1]), 0))
    assert afstand.min() >= 295, "niets in de strook die de gewone wereld al vult"
    assert afstand.max() <= verteland.VER + 10
    boom, huis = d[d[:, 0] < 2], d[d[:, 0] == 2]
    assert (boom[:, 1] < 0).sum() > 3 * (boom[:, 1] > 0).sum() > 0, "bos links, alleen hagen en losse bomen rechts"
    assert len(huis) > 40 and (huis[:, 1] > 990).all() and (huis[:, 1] < 1410).all()
    assert (d[:, 0] == 3).any(), "een dorp heeft een kerk"


def test_bestand():
    with tempfile.TemporaryDirectory() as m:
        pad = Path(m) / "verte.pts"
        b = verteland.binnen([(1, 2, 3, 1.0, 1)] * 9, [(5, 6, 7, 8, 9, 4, 0.5)])
        assert verteland.schrijf(pad, b) == 4  # een op de drie bomen, en elk huis
        t = np.frombuffer(pad.read_bytes(), "<f4").reshape(-1, 8)
        assert sorted(t[:, 0]) == [11, 11, 11, 12] and t[-1, 7] == 0.5
        # te veel voor één bestand: de kerken en huizen blijven, en twee keer schrijven geeft hetzelfde
        veel = np.zeros((verteland.MAX * 2, 8))
        veel[::500, 0], veel[1::40, 0], veel[2::700, 0] = 3, 2, 12
        assert verteland.schrijf(pad, veel) == verteland.MAX
        eerst = pad.read_bytes()
        soort = np.frombuffer(eerst, "<f4").reshape(-1, 8)[:, 0]
        for s in (2, 3, 12):
            assert (soort == s).sum() == (veel[:, 0] == s).sum(), f"soort {s} hoort compleet te blijven"
        assert verteland.schrijf(pad, veel) == verteland.MAX and pad.read_bytes() == eerst
        # zelfs als er te veel huizen zijn blijven de kerken
        veel[:, 0] = 2
        veel[::500, 0] = 3
        verteland.schrijf(pad, veel)
        assert (np.frombuffer(pad.read_bytes(), "<f4").reshape(-1, 8)[:, 0] == 3).sum() == len(veel[::500])


def test_ruit():
    """De speler leest de maat van een ruit uit de puntkleur (ruit() in gpu.js)."""
    o = Out()
    o.quad("glass", *np.array([(0, 0, 0), (2, 0, 0), (2, 1.6, 0), (0, 1.6, 0.0)]), np.ones(3))
    kleur = np.asarray(o.d["glass"][2], float)
    assert np.allclose(kleur[0], (2 / 8, 1.6 / 8, 0.85), atol=0.01)


if __name__ == "__main__":
    test_buiten()
    test_bestand()
    test_ruit()
    print("verteland: in orde")
