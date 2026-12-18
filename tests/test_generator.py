"""Rondjesgenerator en polyline-decoder (zonder internet). Draaien: python -m tests.test_generator"""

import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import generator as gen  # noqa: E402


def test_polyline():
    p = gen.decode_polyline("_p~iF~ps|U_ulLnnqC_mqNvxq`@")
    assert p == [(38.5, -120.2), (40.7, -120.95), (43.252, -126.453)], p


def fake_route(wps, profile):
    """Nagebootste BRouter: rechte lijnen tussen de tussenpunten."""
    out = []
    for a, b in zip(wps, wps[1:]):
        for t in np.linspace(0, 1, 40, endpoint=False):
            out.append([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, 10.0])
    out.append([wps[-1][0], wps[-1][1], 10.0])
    return out


def test_generate():
    res = gen.generate_loops(52.99, 6.56, 20, route_fn=fake_route)
    print([(r["direction"], round(r["length"]), r["overlap"]) for r in res])
    assert len(res) == 3 and all(abs(r["length"] - 20000) < 4000 for r in res)
    assert res[0]["score"] >= res[-1]["score"]


if __name__ == "__main__":
    test_polyline()
    test_generate()
    print("OK generator")
