"""Huizen per gebied (app3d/karakter.py): de juiste muren en daken, tags op de kaart gaan voor, en buren passen bij elkaar."""

import sys
import types
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app3d import gebied, karakter

g = {q["id"]: q for q in karakter.data()["gebieden"]}
assert set(g) == {q["id"] for q in gebied.GEBIEDEN}
for q in gebied.GEBIEDEN:
    assert karakter.bij(q["lat"], q["lon"])["id"] == q["id"], q["id"]
assert karakter.bij(48.85, 2.35) is None and karakter.bij(50.518, 5.24)["id"] == "ardennen"
manifest = (Path(karakter.__file__).parents[1] / "web3d/packs/europa/textures/assets.json").read_text()
for q in g.values():
    for soort, *_ in q["bouw"]["muur"] + q["bouw"]["dak"]:
        assert f'"eu_{soort}"' in manifest, (q["id"], soort)


def huis(gid, oid, t=None, wat="vrij", jaar=1900, muur="eu_klinker", dak="zadel"):
    plan = types.SimpleNamespace(ontwerp=types.SimpleNamespace(gebruik=wat), jaar=jaar, dak=dak)
    st = dict(wall=muur, tint=np.ones(3), roof="eu_dakpan", roofcol=np.ones(3), accent="", shutters=False)
    return karakter.stijl(g.get(gid), dict(st), t or {}, plan, ("straat", oid // 6), oid)


rij = [huis("mallorca", i) for i in range(300)]
eigen = {"eu_" + m[0] for m in g["mallorca"]["bouw"]["muur"]}
assert {h["wall"] for h in rij} <= eigen, {h["wall"] for h in rij}
assert {huis("mallorca", i, wat="garage")["wall"] for i in range(60)} <= eigen, "geen bakstenen garage op Mallorca"
nl = [huis("rijk-van-nijmegen", i)["wall"] for i in range(300)]
assert sum(w == "eu_klinker" for w in nl) > 100, "in Nijmegen wel baksteen"
assert huis("mallorca", 5, {"building:material": "brick"})["wall"] == "eu_klinker", "wat de kaart zegt, gaat voor"
assert huis(None, 5)["wall"] == "eu_klinker" and huis("mallorca", 3, wat="kerk", muur="eu_kalk")["wall"] == "eu_kalk"
zelfde = np.mean([huis("dolomieten", 6 * i)["wall"] == huis("dolomieten", 6 * i + 1)["wall"] for i in range(200)])
los = np.mean([huis("dolomieten", 6 * i)["wall"] == huis("dolomieten", 6 * i + 7)["wall"] for i in range(200)])
assert zelfde > los + 0.1, (zelfde, los)
vak = lambda gid, jaar: sum(
    "building:architecture" in karakter.vakwerk(g[gid], {}, jaar, "woning", i) for i in range(300)
)
assert vak("teutoburgerwoud", 1850) > 60 and vak("teutoburgerwoud", 1980) == 0 and vak("mallorca", 1850) == 0
print("OK karakter")
