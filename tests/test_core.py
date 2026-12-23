"""Kern zonder internet: route inlezen, opnieuw bemonsteren, GPX heen en terug, GPS-heen-en-weertjes eruit.

Draaien: python -m tests.test_core
"""

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.route import Route, remove_backtracks, route_from_coords, route_from_gpx  # noqa: E402

LAT0, LON0 = 52.2, 8.05


def local(xy, name="t"):
    """Route uit lokale meters (x oost, y noord)."""
    xy = np.asarray(xy, float)
    lat = LAT0 + xy[:, 1] / 6371000 * 180 / math.pi
    lon = LON0 + xy[:, 0] / (6371000 * math.cos(math.radians(LAT0))) * 180 / math.pi
    return Route(name, lat, lon, np.zeros(len(lat)))


def make_route():
    # 400 m naar het oosten, dan 300 m naar het noorden, met een heuvel
    pts = [
        [6.5 + i * 10 / (111320 * math.cos(math.radians(52.9))), 52.9, 10 + 8 * math.sin(i / 40 * math.pi)]
        for i in range(41)
    ]
    pts += [[pts[-1][0], 52.9 + i * 10 / 111320, 10] for i in range(1, 31)]
    return route_from_coords(pts, "test")


def test_route():
    r = make_route()
    assert 690 < r.length < 710, r.length
    assert abs(r.heading[5] - 90) < 3 and abs(r.heading[-5] - 0) < 3
    assert r.grade.max() > 0.01 and r.grade.min() < -0.01
    r2 = route_from_gpx(r.to_gpx())
    assert abs(r2.length - r.length) < 1


def test_gpx_name():
    gpx = (
        '<?xml version="1.0"?><gpx version="1.1"><trk><name>Rondje Haren</name><trkseg>'
        + "".join(f'<trkpt lat="{53.17 + i * 4e-4:.5f}" lon="6.6"><ele>3</ele></trkpt>' for i in range(30))
        + "</trkseg></trk></gpx>"
    )
    assert route_from_gpx(gpx, "bestand").name == "Rondje Haren"


def test_backtracks():
    xs = list(range(0, 301, 3)) + [296, 292] + list(range(295, 600, 3))  # 8 m terug en weer vooruit
    r = local([(x, 0) for x in xs])
    o = remove_backtracks(r)
    assert o.length < r.length - 10 and abs(o.length - 597) < 6, (r.length, o.length)
    hair = (
        [(x, 0) for x in range(0, 201, 4)]
        + [(200 + 4 * math.sin(a), 4 - 4 * math.cos(a)) for a in np.linspace(0.2, math.pi - 0.2, 10)]
        + [(x, 8) for x in range(200, -1, -4)]
    )  # haarspeld: blijft
    r = local(hair)
    assert abs(remove_backtracks(r).length - r.length) < 1
    back = [(x, 0) for x in range(0, 501, 4)] + [(x, 0.5) for x in range(496, -1, -4)]  # heen en terug: alleen de punt
    r = local(back)
    assert r.length - remove_backtracks(r).length < 45


def test_langzaam_omhoog():
    """Weinig watt op een heel steil stuk: kruipen, maar nooit stilvallen (tot en met 15.3 bleef je daar staan)."""
    from app.physics import Bike, step

    for watt, helling in ((114, 0.17), (114, 0.25), (60, 0.12)):
        v = 0.0
        for _ in range(600):
            v = step(v, watt, helling, 0.1, Bike())
        assert 0.4 < v < 1.2, (watt, helling, v)
    v = 5.0
    for _ in range(600):
        v = step(v, 0, 0.05, 0.1, Bike())
    assert v == 0, "zonder trappen val je omhoog wel stil"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
