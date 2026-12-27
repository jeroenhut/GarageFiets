"""Het wegdek van de route volgens de kaart (app3d/wegdek.py): de goede weg, de goede grens, en een oude wereld."""

import json
import math
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.route import R_EARTH
from app3d import wegdek

O = dict(lat=50.79, lon=3.71)
K = math.radians(1) * R_EARTH
KX = K * math.cos(math.radians(O["lat"]))


def weg(punten, **tags):
    """Een weg uit de kaart, met punten in meters (oost, zuid)."""
    g = [dict(lat=O["lat"] - z / K, lon=O["lon"] + x / KX) for x, z in punten]
    return dict(
        type="way",
        id=1,
        tags={"highway": "unclassified"} | {k.replace("_", ":"): v for k, v in tags.items()},
        geometry=g,
    )


kaart = [
    weg([(0, 0), (300, 0)], surface="asphalt"),
    weg([(300, 0), (700, 0)], surface="sett"),
    weg([(700, 0), (1000, 0)], surface="concrete:plates"),
    weg([(1000, 0), (1200, 0)], surface="paving_stones"),
    weg([(150, -80), (150, 80)], surface="cobblestone"),  # kruist: telt niet
    weg([(0, 3), (1200, 3)], highway="footway", surface="paving_stones"),  # stoep ernaast: telt niet
    weg([(500, -4), (500, 4)], surface="asphalt"),
    weg([(1200, 0), (1206, 0)], surface="asphalt"),  # te kort om te tellen
    weg([(1206, 0), (1400, 0)], highway="track"),
]
x = np.arange(0, 1400, 2.0)
r = wegdek.langs(x, np.zeros(len(x)), 2.0, O, kaart)
assert [q[2] for q in r] == ["kassei", "beton", "klinker", "grind"], r
for (a, b, _), (c, d) in zip(r, ((300, 700), (700, 1000), (1000, 1200), (1200, 1400))):
    assert abs(a - c) <= 8 and abs(b - d) <= 8, r
assert wegdek.langs(x, np.zeros(len(x)), 2.0, O, []) == [] == wegdek.langs(x, np.zeros(len(x)) + 900, 2.0, O, kaart)

# een wereld van een oudere versie: de eerste keer uitrekenen, daarna uit het bestand
tmp = Path(tempfile.mkdtemp())
(tmp / "world.json").write_text(json.dumps(dict(origin=O, route=dict(x=x.tolist(), z=[0] * len(x), step=2.0))))
assert wegdek.van_wereld(tmp, tmp / "osm3d.json")["stukken"] == [] and not (tmp / "dek.json").exists(), (
    "geen kaart: niet bewaren"
)
(tmp / "osm3d.json").write_text(json.dumps(dict(elements=kaart)))
assert wegdek.van_wereld(tmp, tmp / "osm3d.json")["stukken"] == r and (tmp / "dek.json").is_file()
(tmp / "osm3d.json").unlink()
assert wegdek.van_wereld(tmp, tmp / "osm3d.json")["stukken"] == r, "uit dek.json"
print("OK wegdek", r)
