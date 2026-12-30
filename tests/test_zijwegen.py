"""Zijwegen (app3d/zijwegen.py): geen gat bij een keerpunt, goede aansluitingen, niets op de weg.
Draaien: python -m tests.test_zijwegen"""

import json, math, sys, tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np

from app.route import R_EARTH, route_from_coords
from app3d import landcover, zijwegen
from app3d.kaart import _tris, read_glb
from app3d.world import build_world

LAT, LON = 52.16, 8.04
KX = math.degrees(1 / R_EARTH) / math.cos(math.radians(LAT))
KY = math.degrees(1 / R_EARTH)


def ll(x, y):
    return {"lat": LAT + KY * y, "lon": LON + KX * x}


class Hills:
    """Golvend terrein met een dwarshelling, zodat zijwegen scheef zouden hangen zonder correctie."""

    def sample(self, la, lo):
        x, y = (np.asarray(lo) - LON) / KX, (np.asarray(la) - LAT) / KY
        return 100 + 5 * np.sin(x / 90) + 4 * np.sin(y / 70) + 0.03 * y


def scene():
    """Heen over een straat, bij x=600 keren terwijl de weg doorloopt, en terug. Met allerlei zijwegen."""
    # keerpunt valt niet precies op een routepunt (elke 2 m), net als bij een echt GPS-spoor
    xs = np.r_[np.arange(0, 600, 5), 600.7, np.arange(595, 99, -5)]
    dem = Hills()
    pts = [ll(x, 0.0) for x in xs]
    rt = route_from_coords([[p["lon"], p["lat"], float(dem.sample(p["lat"], p["lon"]))] for p in pts], "Proefdorp")
    els = []

    def way(tags, ps):
        els.append({"type": "way", "id": 1000 + len(els), "tags": tags, "geometry": [ll(*p) for p in ps]})

    way({"highway": "residential"}, [(-60, 0), (302, 0), (760, 0)])  # loopt 160 m door voorbij het keerpunt
    way({"highway": "residential"}, [(120, 0), (122, 45), (170, 80), (240, 84)])
    way({"highway": "service"}, [(170, 80), (150, 130)])
    way({"highway": "track"}, [(420, 0), (430, 60), (520, 110), (600, 105)])
    way({"highway": "tertiary"}, [(330, -200), (328, 0), (335, 200)])
    way({"highway": "footway", "surface": "paving_stones"}, [(200, 0), (196, -40), (240, -60)])
    way({"highway": "service", "tunnel": "yes"}, [(500, -60), (500, 60)])
    way({"landuse": "meadow"}, [(-50, -250), (780, -250), (780, 250), (-50, 250), (-50, -250)])
    for k in range(14):
        x, y = 140 + 14 * (k // 2), 96 if k % 2 else 58
        way({"building": "house"}, [(x, y), (x + 9, y), (x + 9, y + 8), (x, y + 8), (x, y)])
    # half over de rand van het terrein (300 m), ruim 6 m lager dan de start
    way({"building": "house"}, [(-219, -219), (-203, -219), (-203, -203), (-219, -203), (-219, -219)])
    way({"barrier": "fence"}, [(400, 30), (460, 30)])  # hek dwars over het karrenspoor
    return rt, els, dem


def build(out: Path):
    rt, els, dem = scene()
    with patch.object(landcover, "sample", return_value=None):
        st = build_world(rt, out, dem=dem, elements=els)
    return rt, els, st


def _cover(out: Path, names):
    """Rijvlak-driehoeken uit alle tegels als [(3 x 3)]."""
    tri = []
    for f in sorted((out / "tiles").glob("*_*.glb")):
        if "meshopt" in f.name:
            continue
        for name, prims in read_glb(f).items():
            if name in names:
                for P, _, i in prims:
                    tri.append(P[_tris(P, i)])
    return np.concatenate(tri) if tri else np.zeros((0, 3, 3))


def _height(tri, x, z):
    """Hoogste vlak op (x, z), of None."""
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    near = (
        (tri[:, :, 0].min(1) <= x)
        & (tri[:, :, 0].max(1) >= x)
        & (tri[:, :, 2].min(1) <= z)
        & (tri[:, :, 2].max(1) >= z)
    )
    a, b, c = a[near].astype(float), b[near].astype(float), c[near].astype(float)
    area = (b[:, 0] - a[:, 0]) * (c[:, 2] - a[:, 2]) - (b[:, 2] - a[:, 2]) * (c[:, 0] - a[:, 0])
    ok = np.abs(area) > 1e-9
    a, b, c, area = a[ok], b[ok], c[ok], area[ok]
    u = ((x - a[:, 0]) * (c[:, 2] - a[:, 2]) - (z - a[:, 2]) * (c[:, 0] - a[:, 0])) / area
    v = ((b[:, 0] - a[:, 0]) * (z - a[:, 2]) - (b[:, 2] - a[:, 2]) * (x - a[:, 0])) / area
    hit = (u >= 0) & (v >= 0) & (u + v <= 1)
    y = a[:, 1] + u * (b[:, 1] - a[:, 1]) + v * (c[:, 1] - a[:, 1])
    return float(y[hit].max()) if hit.any() else None


def _inside(tri, x, z):
    a, b, c = tri[:, 0, [0, 2]], tri[:, 1, [0, 2]], tri[:, 2, [0, 2]]
    area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    ok = np.abs(area) > 1e-9
    a, b, c, area = a[ok], b[ok], c[ok], area[ok]
    u = ((x - a[:, 0]) * (c[:, 1] - a[:, 1]) - (z - a[:, 1]) * (c[:, 0] - a[:, 0])) / area
    v = ((b[:, 0] - a[:, 0]) * (z - a[:, 1]) - (b[:, 1] - a[:, 1]) * (x - a[:, 0])) / area
    return bool(((u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)).any())


def test_surfaces():
    s = zijwegen.surface_of
    assert s({"highway": "residential"}) == "roads"
    assert s({"highway": "track"}) == "tracks" and s({"highway": "track", "surface": "asphalt"}) == "roads"
    assert s({"highway": "footway", "surface": "sett"}) == "setts"


def test_side_roads():
    out = Path(tempfile.mkdtemp()) / "world"
    rt, els, st = build(out)
    w = json.loads((out / "world.json").read_text("utf-8"))
    ride = _cover(out, ("roads", "tracks", "setts"))
    # 1. voorbij het keerpunt loopt het asfalt door: geen gat tussen het einde van de route en de zijweg
    tip = max(w["route"]["x"])  # de laatste meters heen en weer haalt remove_backtracks eraf
    half = max(w["road"]["width"]) / 2
    gaps = [d for d in np.arange(half, 40, 0.5) if not _inside(ride, tip + d, 0.0)]
    assert not gaps, f"gat in het asfalt voorbij het keerpunt: {gaps[:5]} m"
    assert set(w["road"]["width"]) == {5.5}, f"route neemt breedte van zijwegen over: {set(w['road']['width'])}"
    # 0. een huis over de rand van het terrein staat op de grond en niet op de hoogte van de start (15.4)
    huis = np.concatenate(
        [
            P[(np.abs(P[:, 0] + 211) < 14) & (np.abs(P[:, 2] - 211) < 14)]
            for f in (out / "tiles").glob("*_*.glb")
            if "meshopt" not in f.name
            for naam, prims in read_glb(f).items()
            if naam.startswith("b_")
            for P, _, _ in prims
        ]
    )
    assert len(huis) and huis[:, 1].max() < 3, f"huis zweeft: nok op {huis[:, 1].max():.1f} m"
    # 1b. geen berm of terrein boven het wegdek, ook niet vlak vóór en voorbij het keerpunt
    n_out = int(np.argmax(w["route"]["x"])) + 1
    ground = _cover(out, ("terrain",))
    for x in np.arange(540, tip + half, 0.5):
        for z in (-1.8, 0.0, 1.8):
            y = float(np.interp(min(x, tip), w["route"]["x"][:n_out], w["route"]["y"][:n_out]))
            top = _height(ground, x, z)
            assert top is None or top < y + 0.03, f"gras over de weg bij x={x} z={z}: {top - y:.2f} m erboven"
    # 2. zijwegen liggen er, de tunnel niet
    assert _inside(ride, 328.5, 60) and _inside(ride, 121.0, -20), "zijweg ontbreekt"
    assert not _inside(ride, 500.0, -40) and not _inside(ride, 500.0, 40), "tunnel is op het terrein getekend"
    # 3. aansluitingen op de route: residential, track, tertiary (2 kanten), voetpad; heen en terug tellen niet dubbel
    assert st["check"]["junctions"] >= 4, st["check"]
    # 4. elk soort oppervlak is aanwezig
    for name in (k for k in zijwegen.SURFACES if k != "gazon"):
        assert len(_cover(out, (name,))), f"geen {name}"
    # 5. geen planten, hekken of borden op een zijweg
    for f in (out / "tiles").glob("*.json"):
        for kind, items in json.loads(f.read_text("utf-8")).items():
            for p in items:
                assert not _inside(ride, p[0], p[2]), f"{kind} op een zijweg bij {p[:3]}"
    print("aansluitingen", st["check"]["junctions"], "vlak gelegde cellen", st["check"]["terrain_levelled"])


def kruising():
    """Over een provinciale weg, linksaf een kleinere weg op (de grote loopt door), en daarna een grotere weg oversteken."""
    pts = [ll(x, 0.0) for x in range(-300, 0, 5)] + [ll(0.0, y) for y in range(0, 500, 5)]
    rt = route_from_coords([[p["lon"], p["lat"], 20.0] for p in pts], "Kruising")
    els = []

    def way(tags, ps):
        els.append({"type": "way", "id": 2000 + len(els), "tags": tags, "geometry": [ll(*p) for p in ps]})

    way({"highway": "secondary", "width": "7"}, [(-400, 0), (-150, 0), (0, 0), (180, 4), (400, 10)])
    way({"highway": "unclassified", "width": "5.6"}, [(0, 0), (0, 120), (0, 250), (0, 560)])
    way({"highway": "tertiary", "width": "6.5"}, [(-300, 190), (0, 250), (300, 310)])  # schuin
    way({"landuse": "meadow"}, [(-450, -250), (450, -250), (450, 650), (-450, 650), (-450, -250)])

    class Vlak:
        def sample(self, la, lo):
            return np.full(np.shape(la), 20.0) + 0.01 * (np.asarray(lo) - LON) / KX

    return rt, els, Vlak()


def test_vreemde_vlakken():
    """Bij Calpe bleef na het aftrekken van de weg een stoep met losse lijntjes over. Zo'n verzameling heeft geen rand, en
    toen stopte de hele bouw (30 december 2026). Eén vreemde tegel mag nooit een wereld tegenhouden."""
    from unittest.mock import patch

    from shapely import GeometryCollection, LineString, box
    from shapely import Polygon as Veelhoek

    from app3d import straatvlak as sv

    los = GeometryCollection([box(0, 0, 4, 4), LineString([(6, 6), (9, 9)])])
    assert los.boundary is None and sv.alleen_vlak(los).equals(box(0, 0, 4, 4))
    assert sv.alleen_vlak(GeometryCollection([LineString([(6, 6), (9, 9)])])).is_empty
    vlak = box(0, 0, 1, 1)
    assert sv.alleen_vlak(vlak) is vlak and sv.alleen_vlak(Veelhoek()).is_empty

    weg = dict(lijn=np.array([[20.0, 100.0], [180.0, 100.0]]), w=6.0, soort="roads", kleur=(0.5,) * 3)
    weg |= dict(straat=True, auto=True, kom=[True, True])
    S = sv.Straatvlak([weg], box(90, 0, 98, 200), None, None, [], 500.0, (0.0, 0.0, 10.0))
    kennis = S, lambda P, lift: np.full(len(P), lift), lambda P, soort: np.tile(0.5, (len(P), 3))
    goed = sv.teken_tegel(kennis, 0, 0)
    assert {"roads", "pavement", "randen"} <= {q[0] for q in goed[1]}
    echt, keer = S.tegel_vlakken, []

    def stuk(*a, **k):
        keer.append(k)
        if len(keer) < 3:
            raise AttributeError("'NoneType' object has no attribute 'intersection'")
        return echt(*a, **k)

    with patch.object(S, "tegel_vlakken", stuk):
        assert sv.teken_tegel(kennis, 0, 0)[1] and len(keer) == 3


def test_kruising(out=None):
    out = out or Path(tempfile.mkdtemp()) / "world"
    rt, els, dem = kruising()
    with patch.object(landcover, "sample", return_value=None):
        build_world(rt, out, dem=dem, elements=els)
    w = json.loads((out / "world.json").read_text("utf-8"))
    k = w["road"]["kruis"]
    assert len(k) == 2 and k[0][0] < 299 < k[0][1] and k[1][0] < 549 < k[1][1], k
    assert k[0][1] - k[0][0] < 30, "de route houdt te lang geen strepen"
    streep = _cover(out, ("marks",))
    # de buitenste kantstreep van de provinciale weg loopt over het kruispunt door (z = zuid)
    x0 = w["route"]["x"][0] + 300  # de wereld telt vanaf het begin van de route
    z0 = w["route"]["z"][0]
    half = 3.5 - 0.285
    mist = [
        x
        for x in np.arange(-7, 7, 0.5)
        if not any(_inside(streep, x0 + x, z0 + half + q) for q in np.arange(-0.4, 0.41, 0.05))
    ]
    assert len(mist) <= 1, f"kantstreep van de hoofdweg heeft een gat bij {mist}"
    # aan de kant van de zijweg is hij open
    assert not _inside(streep, x0, z0 - half), "kantstreep loopt door over de monding van de zijweg"
    # nergens gras in het kruispunt
    ride = _cover(out, ("roads",))
    for x in np.arange(-8, 12, 0.7):
        assert _inside(ride, x0 + x, z0 + 3.2), f"gat in het asfalt van de hoofdweg bij {x:.1f}"


if __name__ == "__main__":
    test_surfaces()
    test_side_roads()
    test_kruising()
    test_vreemde_vlakken()
    print("OK zijwegen")
