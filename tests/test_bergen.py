"""Een bergweg langs het water in Italië: keermuren, vangrails, en alles gaat als gewone json naar schijf.
Tot en met 15.4 mislukte elke bouw in de bergen op 'int64 is not JSON serializable' (Domaso, 24 dec 2026).
Draaien: python -m tests.test_bergen"""

import json, math, sys, tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np

from app.route import R_EARTH, route_from_coords
from app3d import landcover
from app3d.world import build_world, gewoon

LAT, LON = 46.16, 9.31  # boven Domaso
KX = math.degrees(1 / R_EARTH) / math.cos(math.radians(LAT))
KY = math.degrees(1 / R_EARTH)


def ll(x, y):
    return {"lat": LAT + KY * y, "lon": LON + KX * x}


class Helling:
    """Een steile berghelling met een meer op 200 m aan de voet."""

    def sample(self, la, lo):
        y = (np.asarray(la) - LAT) / KY
        return np.maximum(200.0, 300 + 1.6 * y + 0 * np.asarray(lo))


def bouw(uit):
    dem = Helling()
    pts = [ll(x, 40 * math.sin(x / 110)) for x in np.arange(0, 900, 5)]
    rt = route_from_coords([[p["lon"], p["lat"], float(dem.sample(p["lat"], p["lon"]))] for p in pts], "Bergweg")
    way = lambda i, tags, ps: {"type": "way", "id": i, "tags": tags, "geometry": [ll(*p) for p in ps]}
    els = [
        way(
            1,
            {"natural": "water", "name": "Lago"},
            [(-300, -600), (1200, -600), (1200, -62), (-300, -62), (-300, -600)],
        ),
        way(2, {"building": "house"}, [(300, 60), (312, 60), (312, 70), (300, 70), (300, 60)]),
        way(3, {"highway": "secondary"}, [(x, 40 * math.sin(x / 110)) for x in range(-40, 960, 20)]),
    ]
    with patch.object(landcover, "sample", return_value=None):
        return build_world(rt, uit, dem=dem, elements=els)


def test_bergweg():
    uit = Path(tempfile.mkdtemp()) / "world"
    st = bouw(uit)
    assert st["walls"] > 50, "geen keermuur langs een steile helling"
    assert st["guardrails"] > 50, "geen vangrail langs de afgrond"
    for naam in ("world.json", "keuzes.json"):
        json.loads((uit / naam).read_text("utf-8"))
    assert type(st["walls"]) is int


def test_gewoon():
    assert (
        json.dumps({"a": np.int64(3), "b": np.arange(2), "c": np.float32(0.5)}, default=gewoon)
        == '{"a": 3, "b": [0, 1], "c": 0.5}'
    )


if __name__ == "__main__":
    test_gewoon()
    test_bergweg()
    print("OK bergen")
