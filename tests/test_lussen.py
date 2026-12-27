"""Echte rondes (15.16): de grote ronde door een gebied sluit (app3d/toerlus.py), en de rittenmaker vindt rondes in het net
(app/lussen.py). Draaien: python -m tests.test_lussen"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np

from app import standaard, training as T
from app.lussen import Vakken
from app.physics import Bike
from app.wegennet import Net
from app3d import gebied, toerlus

BIKE = Bike(rider_kg=76, bike_kg=11)
LAT, LON = 52.0, 6.0


class Dem:
    fijn, bron = True, "proef"

    def sample(self, la, lo):
        x, y = (np.asarray(lo) - LON) * 68500, (np.asarray(la) - LAT) * 111320
        return 40 + 60 * np.exp(-(((x - 3000) / 900) ** 2)) + 3 * np.sin(y / 800)


def raster(n=9, stap=2000.0, weg=lambda a, b: False):
    """Wegen in een licht scheef raster, zonder de stukken waarvoor weg(a, b) waar is."""
    rng = np.random.default_rng(2)
    P = {
        (i, j): ((i - n // 2) * stap, (j - n // 2) * stap) + rng.uniform(-250, 250, 2)
        for i in range(n)
        for j in range(n)
    }
    els = []
    for (i, j), p in P.items():
        for q in ((i + 1, j), (i, j + 1)):
            if q not in P or weg((i, j), q):
                continue
            m = np.linspace(p, P[q], 12)
            geo = [dict(lat=LAT + y / 111320, lon=LON + x / 68500) for x, y in m]
            ids = [f"{i}_{j}", *(f"{i}_{j}_{q[0]}_{q[1]}_{k}" for k in range(1, 11)), f"{q[0]}_{q[1]}"]
            els.append(
                dict(
                    type="way",
                    id=len(els),
                    tags=dict(highway="tertiary", name=f"Weg {len(els)}"),
                    nodes=ids,
                    geometry=geo,
                )
            )
    return els


G = dict(id="proef", naam="Proef", lat=LAT, lon=LON, straal=9.0, km=85, duur=[90, 330], klimmen=[], streek="", tekst="")


def test_ronde_sluit():
    net, _ = gebied.in_kaart(G, Dem(), 250, BIKE, els=raster())
    n = Net(net)
    som = sum(r["L"] for r in net["randen"])
    assert 50e3 < som < 160e3, som
    vak = Vakken(n)
    assert len(vak.goed) >= 2 and all(vak.opp[i] > 0 for i in vak.goed)
    for uur, minst in ((1, 85), (1.5, 90), (2, 85)):
        ritten = T.ontwerp(n, [T.Blok("duur", 3600 * uur, 0.65, 0)], 250, BIKE, varianten=3)
        assert ritten and ritten[0]["nieuw"] >= minst and ritten[0]["keren"] == 0, (uur, [r["nieuw"] for r in ritten])
        assert abs(ritten[0]["duur"] / 3600 / uur - 1) < 0.17
        for r in ritten:  # alles sluit op elkaar aan, en de rit eindigt waar hij begon
            b = [q[0] for q in r["stukken"]]
            assert all(n.eind(x) == n.kop(y) for x, y in zip(b, [*b[1:], b[0]])) and not any(n.dicht[x] for x in b)


def test_schakel():
    """Twee dorpen met één weg ertussen: ligt er een tweede weg, dan komt die erbij; anders vervalt het kleine deel."""
    for twee in (True, False):
        open_ = {((3, 1), (4, 1))} | ({((3, 3), (4, 3))} if twee else set())
        els = raster(8, 1500.0, lambda a, b: a[0] == 3 and b[0] == 4 and (a, b) not in open_)
        K = gebied.Graaf.uit_osm(els, LAT, LON).hoogtes(Dem())
        L = np.array([r["L"] for r in K.randen])
        nr = {(r["a"], r["b"]): e for e, r in enumerate(K.randen)}
        nr |= {(b, a): e for (a, b), e in nr.items()}
        blok = lambda i0, i1, j0, j1: [
            ((i, j), q)
            for i in range(i0, i1 + 1)
            for j in range(j0, j1 + 1)
            for q in ((i + 1, j), (i, j + 1))
            if q[0] <= i1 and q[1] <= j1
        ]
        links, rechts = blok(1, 3, 1, 3), blok(4, 5, 1, 2)
        net = {nr[f"{a[0]}_{a[1]}", f"{b[0]}_{b[1]}"] for a, b in [*links, *rechts, ((3, 1), (4, 1))]}
        toerlus.zonder_schakels(K, net, set(), L * 1.0, L, 90e3)
        brug, _ = toerlus.bruggen(K, net)
        assert L[list(brug)].sum() < 3200, "geen lange weg die je heen en terug moet"
        assert (nr["3_1", "4_1"] in net) == twee


def test_midden_van_de_zone():
    """Elk doel ligt precies halverwege een zone, ook als je je zones zelf hebt aangepast."""
    for z in (standaard.COGGAN, (50, 70, 85, 100, 115, 140)):
        midden = {round(standaard.midden(k, z), 3) for k in range(2, 8)}
        for sleutel, (_, w) in standaard._maak(z).items():
            hard = [s for s in w.steps if s.start == s.end and s.start != 0.5]
            if "over" in sleutel:  # wisselt met opzet; het gemiddelde ligt in het midden
                gem = 100 * sum(s.start * s.duration for s in hard) / sum(s.duration for s in hard)
                assert abs(gem - standaard.midden(4, z)) < 0.01
            else:
                assert {round(100 * s.start, 3) for s in hard} <= midden, sleutel
    assert standaard.midden(2, standaard.COGGAN) == 65 and standaard.midden(4, standaard.COGGAN) == 97.5
    assert standaard.training("tempo-3-x-12-minuten-sweet-spot").name == "Tempo 3 x 12 minuten"


if __name__ == "__main__":
    test_ronde_sluit()
    test_schakel()
    test_midden_van_de_zone()
    print("rondes en zones: in orde")
