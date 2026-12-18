"""3D-wereld bouwen uit nagemaakte OSM-, hoogte- en straatbeeldgegevens."""

import sys, json, math, tempfile, time
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.route import route_from_coords
from app3d.world import build_world

LAT0, LON0 = 52.99, 6.56
MLAT, MLON = 1 / 111320, 1 / (111320 * math.cos(math.radians(LAT0)))


def ll(e, n):  # meters oost/noord -> (lat, lon)
    return LAT0 + n * MLAT, LON0 + e * MLON


def demo_route():
    pts = []
    for e in range(0, 801, 10):  # 800 m naar het oosten
        la, lo = ll(e, 0)
        pts.append([lo, la, 10 + 4 * math.sin(e / 300)])
    for k in range(1, 40):  # bocht naar het noorden (straal 120 m)
        a = k / 40 * math.pi / 2
        la, lo = ll(800 + 120 * math.sin(a), 120 - 120 * math.cos(a))
        pts.append([lo, la, 10 + 4 * math.sin(800 / 300) + k * 0.15])
    for n in range(120, 900, 10):
        la, lo = ll(920, n)
        pts.append([lo, la, pts[-1][2] + 0.05])
    return route_from_coords(pts, "Testrondje 3D")


class FakeDEM:
    def sample(self, lat, lon):
        e = (np.asarray(lon) - LON0) / MLON
        n = (np.asarray(lat) - LAT0) / MLAT
        return (12 + 6 * np.sin(e / 260) * np.cos(n / 330) + 0.004 * n).astype(np.float32)


def way(tags, pts, i=[0]):
    i[0] += 1
    return {"type": "way", "id": i[0], "tags": tags, "geometry": [dict(zip(("lat", "lon"), ll(e, n))) for e, n in pts]}


def demo_osm():
    els = []
    # dorp rechts (zuid) van de eerste rechte stuk: huizen in rijen
    for k in range(14):
        e0 = 80 + k * 22
        els.append(way({"building": "house"}, [(e0, -14), (e0 + 9, -14), (e0 + 9, -25), (e0, -25), (e0, -14)]))
        if k % 3 == 0:
            els.append(
                way(
                    {"building": "house", "building:levels": "1"},
                    [(e0, -40), (e0 + 12, -40), (e0 + 12, -52), (e0, -52), (e0, -40)],
                )
            )
    els.append(way({"building": "barn"}, [(560, 30), (590, 30), (590, 48), (560, 48), (560, 30)]))
    els.append(
        way(
            {"building": "apartments", "building:levels": "4"},
            [(380, 40), (420, 40), (420, 60), (395, 70), (380, 60), (380, 40)],
        )
    )
    els.append(way({"landuse": "residential"}, [(60, -8), (420, -8), (420, -70), (60, -70), (60, -8)]))
    els.append(way({"landuse": "forest"}, [(450, -8), (800, -8), (800, -260), (450, -260), (450, -8)]))
    els.append(way({"landuse": "farmland"}, [(0, 8), (900, 8), (900, 280), (0, 280), (0, 8)]))
    els.append(way({"natural": "water"}, [(600, 120), (700, 120), (700, 200), (600, 200), (600, 120)]))
    els.append(way({"highway": "tertiary"}, [(e, 0) for e in range(0, 801, 50)]))
    els.append(way({"highway": "residential"}, [(250, 0), (250, -80), (250, -150)]))
    els.append(way({"highway": "cycleway"}, [(930, n) for n in range(120, 900, 50)]))
    els.append(way({"natural": "tree_row"}, [(940, n) for n in range(150, 880, 40)]))
    els.append(way({"barrier": "hedge"}, [(20, 12), (440, 12)]))
    for e in range(100, 420, 35):
        la, lo = ll(e, -6)
        els.append({"type": "node", "tags": {"highway": "street_lamp"}, "lat": la, "lon": lo})
    return els


def demo_sides(rt):
    out = []
    for d in np.arange(0, rt.length, 40):
        vill = d < 430
        fore = 450 < d < 800
        rowr = d > 950
        out.append(
            {
                "d": float(d),
                "left": {"veg_high": 0.1, "veg_low": 0.45 if vill else 0.15, "built": 0.05, "color": None},
                "right": {
                    "veg_high": 0.7 if fore else (0.5 if rowr else 0.1),
                    "veg_low": 0.2,
                    "built": 0.4 if vill else 0.0,
                    "color": [0.75, 0.62, 0.45] if vill else None,
                },
                "road": [0.55, 0.23, 0.2] if rowr else [0.3, 0.3, 0.32],
            }
        )
    return out


def build_demo(out: Path):
    rt = demo_route()
    t0 = time.time()
    st = build_world(rt, out, dem=FakeDEM(), elements=demo_osm(), side_samples=demo_sides(rt))
    return rt, st, time.time() - t0


def test_world():
    out = Path(tempfile.mkdtemp()) / "world"
    rt, st, dt = build_demo(out)
    w = json.loads((out / "world.json").read_text())
    print("wereld", st, f"{dt:.1f}s", "route", round(w["length"]), "m", "tegels", len(w["tiles"]))
    assert st["buildings"] >= 19 and st["trees"] > 300 and st["objects"] >= 8 and st["photo_green"] > 0
    # glb geldig (header) en wegen/gebouwen aanwezig
    glbs = list((out / "tiles").glob("*.glb"))
    assert glbs and all(p.read_bytes()[:4] == b"glTF" for p in glbs)
    road_red = [c for c in w["road"]["color"] if c[0] > c[1] + 0.2]
    assert road_red, "rood fietspad uit wegkleur van straatbeelden"
    # weg volgt de route: y bij start ~0
    assert abs(w["route"]["y"][0]) < 0.01


if __name__ == "__main__":
    test_world()
    print("OK wereld")


def test_analyze():
    """Pano met bos links en bakstenen huizen rechts (rijrichting = midden van de pano)."""
    import cv2
    from app3d.analyze import analyze_image

    W, H = 2048, 1024
    img = np.zeros((H, W, 3), np.uint8)
    img[: H // 2] = (235, 200, 160)  # lucht (BGR)
    img[H // 2 :] = (80, 110, 90)
    rng = np.random.default_rng(0)
    # links = yaw -90° -> kolommen rond W/4; rechts = +90° -> rond 3W/4
    for _ in range(900):  # bladeren links
        x, y = int(rng.integers(W // 8, 3 * W // 8)), int(rng.integers(H // 4, int(H * 0.62)))
        cv2.circle(img, (x, y), int(rng.integers(6, 18)), (40, int(rng.integers(110, 170)), 50), -1)
    for k in range(10):  # bakstenen gevels rechts met ramen
        x0 = 5 * W // 8 + k * 26
        cv2.rectangle(img, (x0, int(H * 0.33)), (x0 + 22, int(H * 0.6)), (45, 70, 150), -1)
        cv2.rectangle(img, (x0 + 6, int(H * 0.4)), (x0 + 14, int(H * 0.46)), (40, 40, 40), -1)
    a = analyze_image(img, True, 0.0)
    L, R = a["left"], a["right"]
    print(
        "links", {k: L[k] for k in ("veg_high", "built")}, "rechts", {k: R[k] for k in ("veg_high", "built", "color")}
    )
    assert L["veg_high"] > 0.3 and R["veg_high"] < 0.1
    assert R["built"] > L["built"] and R["color"] and R["color"][0] > R["color"][2]  # roodachtig baksteen


if __name__ == "__main__":
    test_analyze()
    print("OK analyse")
