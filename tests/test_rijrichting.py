"""Rechts rijden: een rotonde linksom (gezien van boven tegen de klok in) en niet tegen een eenrichtingsweg in (15.15)."""

import numpy as np

from app import training as T
from app import wegennet
from app.physics import Bike
from app3d import gebied as GB
from tests import nepgebied as N

r = GB.rijrichting
assert r({}) == (0, False) and r({"oneway": "yes"}) == (1, False) and r({"oneway": "-1"}) == (-1, False)
assert r({"junction": "roundabout"}) == (1, True), "een rotonde is altijd eenrichting, ook zonder oneway"
assert r({"oneway": "yes", "oneway:bicycle": "no"})[0] == 0, "fietsers mogen er tegenin"
assert r({"oneway": "yes", "cycleway": "opposite_lane"})[0] == 0


def kaart(tags):
    """Het kleine heuveltje, waarbij de rondweg eromheen één kant op gaat."""
    els = N.wegen_klein()
    els[0]["tags"].update(tags)
    net, _ = GB.in_kaart(N.KLEIN, N.NepDEMKlein(), 285, Bike(), els=els)
    return net, wegennet.Net(net)


def tegen(net, rit):
    """Hoeveel stukken van deze rit gaan tegen het verkeer in, en hoeveel liggen er op een eenrichtingsweg?"""
    een = [net["randen"][b // 2]["een"] * (-1 if b & 1 else 1) for b in (q[0] for q in rit["stukken"])]
    return sum(q < 0 for q in een), sum(q != 0 for q in een)


blokken = [T.Blok("duur", 5400, 0.63, 0)]
for tags in ({"junction": "roundabout"}, {"oneway": "yes"}, {"oneway": "-1"}):
    net, wegen = kaart(tags)
    assert wegen.dicht.any(), "er is geen enkele richting afgesloten"
    ritten = T.ontwerp(wegen, blokken, 285, Bike(), varianten=2)
    assert ritten
    for rit in ritten:
        fout, op = tegen(net, rit)
        assert op and not fout, (tags, fout, op)

# Zonder eenrichting verandert er niets.
net, wegen = kaart({})
assert not wegen.dicht.any()

# Een doodlopende eenrichtingsweg: dan is alles afsluiten geen optie, en moet het gebied gewoon bruikbaar blijven.
randen = [dict(q, een=0, rond=0) for q in net["randen"]]
randen[int(np.argmin([q["L"] for q in randen]))]["een"] = 1
assert wegennet.Net({**net, "randen": randen}).klimmen
print("rijrichting ok")
