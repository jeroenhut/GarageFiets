"""15.13: een meer zonder valse eilanden op de kaart, voortuinen tot aan de stoep, en echte namen op gevels."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app3d import functies, kaart, osm3d, tuinen

# ---- 1. water blijft water, ook als de bouw het lichter of donkerder maakt; andere grond wordt geen water
for soort, (kleur, _) in osm3d.LAND.items():
    c = np.array([kleur]) * np.array([[0.78], [0.9], [1.0], [1.1], [1.25]])
    is_water = kaart.zelfde_kleur(c, kaart.WATER, 0.07)
    assert is_water.all() if soort == "water" else not is_water.any(), (soort, is_water)
assert kaart.zelfde_kleur(np.array([osm3d.LAND["forest"][0]]) * 1.2, kaart.FOREST, 0.045).all()
vierkant = lambda r: [-r, -r, r, -r, r, r, -r, r]
oud = {"v": 1, "areas": [["w", [vierkant(2000), vierkant(20), vierkant(300)]], ["g", [vierkant(500), vierkant(20)]]]}
nieuw = kaart.zonder_gaten(oud)
assert nieuw["v"] == kaart.VERSIE and len(nieuw["areas"][0][1]) == 2, "alleen het echte eiland blijft"
assert len(nieuw["areas"][1][1]) == 2, "een open plek in het bos blijft"


# ---- 2. een voortuin: gazon tot de stoep, om het fietspad heen, met een opening voor de deur
class Uit:
    def __init__(self):
        self.dozen = []

    def box(self, mat, c, *rest):
        self.dozen.append(np.asarray(c))


def tuin(ruimte, nr, open_=lambda X, Z: np.ones(len(X), bool), buur=lambda q: np.zeros(len(q), bool)):
    uit, dingen, gras, paden = Uit(), [], [], []
    st = dict(spacing=3.1, wall="brick", tint=np.ones(3), trim=np.ones(3))
    soort = tuinen.voortuin(
        uit,
        np.array([0.0, 0.0]),
        np.array([9.0, 0.0]),
        np.array([0.0, 1.0]),
        ruimte,
        st,
        np.random.default_rng(nr),
        h_at=lambda x, z: np.zeros(len(x)),
        vrij=lambda x, z, r: bool(open_(np.array([x]), np.array([z]))[0]),
        inst=lambda k, x, z, *r: dingen.append((k, x, z)),
        strook=lambda A, B, k: paden.append((A, B)),
        leg=gras.append,
        open_=open_,
        buur=buur,
    )
    return soort, uit, dingen, gras, paden


soorten = set()
for nr in range(40):
    soort, uit, dingen, gras, paden = tuin(7.0, nr)
    soorten.add(soort)
    assert gras and max(g[:, 1].max() for g in gras) > 6.5, "het gazon loopt niet tot de stoep"
    pad = paden[0]
    x0, x1 = min(pad[0][0, 0], pad[1][0, 0]), max(pad[0][0, 0], pad[1][0, 0])
    assert not any(k == "eu_haag" and x0 < x < x1 for k, x, _ in dingen), "een haag voor de deur"
assert {"muur", "haag", "hekje"} <= soorten, soorten
assert tuin(1.0, 1)[0] == "stoep" and tuin(60.0, 1)[0] is None
_, _, dingen, gras, _ = tuin(9.0, 3, open_=lambda X, Z: ~((Z > 4) & (Z < 6)))
assert not any(4.1 < z < 5.9 for _, _, z in dingen) and all(not (4.6 < g[:, 1].mean() < 5.4) for g in gras)
buren = lambda q: (q[:, 0] > 11.0) | (q[:, 0] < -0.3)
gras = tuin(7.0, 3, buur=buren)[3]
assert max(g[:, 0].max() for g in gras) < 10.3, "het gazon loopt door tot bij de buren"

# ---- 3. namen
assert functies.naam_van({"shop": "supermarket", "brand": "Jumbo"}) == "Jumbo"
assert functies.naam_van({"amenity": "school", "operator": "Gemeente"}) == ""
assert functies.plaatnaam({"office": "lawyer_x", "name": "Jansen Advocaten"}) == "Jansen Advocaten"
assert functies.plaatnaam({"building": "farm", "name": "Hoeve de Linde"}, True) == "Hoeve de Linde"
assert functies.plaatnaam({"building": "house", "addr:housename": "12"}, True) == ""
assert functies.plaatnaam({"building": "garage", "name": "Garage Noord"}, True) == ""
huis = lambda x: np.array([[x, 0.0], [x + 10, 0.0], [x + 10, 8.0], [x, 8.0], [x, 0.0]])
punt = lambda i, x, y, **t: dict(type="node", id=i, lat=y, lon=x, tags=t)
W = functies.Functies(
    [
        punt(1, 5, -9, shop="bakery", name="Bakker Bart"),
        punt(2, 25, 3, craft="photographer_x", name="Foto Smit"),
    ],
    lambda lat, lon: (lon, lat),
)
bij = W.koppel([(huis(0), {"building": "yes"}, 1), (huis(20), {"building": "yes", "name": "De Eik"}, 2)])
assert bij[0][0][:2] == ("bakker", "Bakker Bart"), "een punt op de stoep hoort bij de winkel erachter"
assert [q[0] for q in W.platen[1]] == ["De Eik", "Foto Smit"]
rand = [(np.array([0.0, 0.0]), np.array([20.0, 0.0]), 20.0, np.array([0.0, -1.0]), True, 10.0)]
veel = [("winkel", f"Winkel {i}" if i % 3 else "", np.array([2.0 * i, 0.0])) for i in range(12)]
gezet = functies.gevel(rand, veel, 0)
assert len(gezet) == 6 and all(q[2] for q in gezet), "past niet alles, dan gaan winkels met een naam voor"
print("OK eilanden, voortuinen en namen")
