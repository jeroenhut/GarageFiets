"""Gebouwen die je alleen van ver ziet: ramen, en een kasteel is geen fabriekshal (15.12.1). Geen internet nodig.
Draaien: python -m tests.test_verre_ramen"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app3d import bouwboek, buildings

# ---- ramen: binnen de gevel, voor de muur, en niet in een schuurtje of hal
a, b, n = np.array([0.0, 0.0]), np.array([20.0, 0.0]), np.array([0.0, 1.0])
st = dict(plain=False, spacing=2.8, trim=np.ones(3) * 0.9)
o = buildings.Out()
k = buildings.ramen_ver(o, a, b, 10.0, 22.0, n, st)
assert k == 4 * 6, k
for mat, per in (("glass", 6), ("trim", 6)):
    p = np.array(o.d[mat][0]).reshape(-1, 3)
    assert len(p) == k * per, "twee driehoeken per vlak"
    assert p[:, 0].min() > 0.3 and p[:, 0].max() < 19.7 and p[:, 1].min() > 10.3 and p[:, 1].max() < 22
    assert (p[:, 2] > 0.05).all()
assert buildings.ramen_ver(buildings.Out(), a, b, 0, 9, n, {**st, "plain": True}) == 0
assert buildings.ramen_ver(buildings.Out(), a, a + [1.5, 0], 0, 9, n, st) == 0
assert buildings.ramen_ver(buildings.Out(), a, b, 0, 2.2, n, st) == 0

# ---- Schloss Iburg, zoals het in OpenStreetMap staat: 2455 m2, was 'industriehof'
slot = {"building": "yes", "historic": "castle", "castle_type": "stately", "name": "Bischöfliche Residenz"}
assert bouwboek.burcht(slot)
plan = bouwboek.kies(slot, "noordzee", (0, 0), 7, "hal", None, 1664, False, 60, False, 2455, 40)
assert plan.ontwerp.gebruik == "klooster", plan.ontwerp
for t in ({"building": "church", "historic": "castle"}, {"building": "yes", "historic": "castle", "ruins": "yes"}):
    assert not bouwboek.burcht(t)
assert not bouwboek.burcht({"building": "yes", "name": "Schlosscafé"}) and not bouwboek.burcht({"building": "house"})
print("ALLES OK")
