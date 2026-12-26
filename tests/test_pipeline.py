"""Hele bouw van een wereld van begin tot eind, met alle internetdiensten nagebootst:
Overpass (OpenStreetMap), Terrarium-hoogte en luchtfoto's. Daarna levert de 3D-server de wereld en de kaart.
Draaien: python tests/test_pipeline.py"""

import sys, json, tempfile, re
from pathlib import Path
import numpy as np, cv2, httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests import test_world as TW
from app import config

tmp = Path(tempfile.mkdtemp())
config.LOCAL_FILE = tmp / "local.json"
config.save({"library_dir": str(tmp / "lib"), "image_cache": str(tmp / "cache")}, None)
config.save(None, {"world3d": {"ortho": True}})


# ---- nagemaakte internetdiensten
def terrarium(z, x, y):
    n = 2**z
    px = (np.arange(256) + 0.5) / 256
    lon = (x + px) / n * 360 - 180
    h = 10 + (lon - TW.LON0) * 2000  # helling naar het oosten
    hh = np.tile(h, (256, 1)) + 32768
    R = np.floor(hh / 256)
    G = np.floor(hh - R * 256)
    B = (hh - R * 256 - G) * 256
    img = np.dstack([B, G, R]).astype(np.uint8)
    return cv2.imencode(".png", img)[1].tobytes()


rt0 = TW.demo_route()
calls = {}


def dbag(p):
    """3DBAG: voor elk demohuis een pand met schuin dak, in het gevraagde vak."""
    x0, y0, x1, y1 = map(float, p["bbox"].split(","))
    uit = []
    for e in TW.demo_osm():
        if "building" not in e.get("tags", {}) or "geometry" not in e:
            continue
        g = np.array([[q["lon"], q["lat"]] for q in e["geometry"]])[:-1]
        x, y = gebouwdata.omreken(4326, 28992, g[:, 0], g[:, 1])
        if len(g) != 4 or not (x0 <= x.mean() < x1 and y0 <= y.mean() < y1):
            continue
        P = np.column_stack([x, y])
        a, b = np.linalg.norm(P[1] - P[0]), np.linalg.norm(P[2] - P[1])
        hoek = float(np.arctan2(*(P[1] - P[0])[::-1]))
        dak, rest = nephuizen.huis("zadel", a, b, 3.0, 6.5, plek=tuple(P.mean(0)), hoek=hoek)
        uit.append(nephuizen.cityjson_deel(f"NL.{e['id']}", dak, rest, 0, 0, 0.0, oorspronkelijkbouwjaar=1934))
    start = int(p["offset"]) // 2
    omzet = {"scale": [0.001] * 3, "translate": [0, 0, 0]}
    return {"features": uit[start : start + 50], "metadata": {"transform": omzet}, "numberMatched": 2 * len(uit)}


def handler(req: httpx.Request):
    u = str(req.url)
    host = req.url.host
    calls[host] = calls.get(host, 0) + 1
    if "overpass" in host:
        return httpx.Response(200, json={"elements": TW.demo_osm()})
    if "3dbag" in host:
        return httpx.Response(200, json=dbag(dict(req.url.params)))
    if "elevation-tiles" in u:
        z, x, y = map(int, re.findall(r"/(\d+)/(\d+)/(\d+)\.png", u)[0])
        return httpx.Response(200, content=terrarium(z, x, y))
    if "pdok" in host or "eox" in host:
        return httpx.Response(
            200, content=cv2.imencode(".jpg", np.full((256, 256, 3), (60, 130, 80), np.uint8))[1].tobytes()
        )
    return httpx.Response(404)


_init = httpx.Client.__init__


def init(self, *a, **k):
    k["transport"] = httpx.MockTransport(handler)
    k.pop("limits", None)
    _init(self, *a, **k)


httpx.Client.__init__ = init

import app.server as gf
from app3d import gebouwdata, landcover, pipeline
from tests import nephuizen

_sample = landcover.sample
landcover.sample = lambda lat, lon, cache=None: None  # GDAL gebruikt geen httpx, test de terugval op OSM
slug = gf._store(
    gf.route_from_coords([[float(lo), float(la), float(e)] for la, lo, e in zip(rt0.lat, rt0.lon, rt0.ele)], "E2E")
)["slug"]
st = pipeline.build(slug, gf.load_route(slug), gf.routes_dir(), "test")
print(json.dumps(st))
print("aanroepen:", calls)
# waar ging de tijd heen, en wat zou eerder vertrekken opleveren (app3d/klok.py)
t = st["tijden"]
assert {"wegen", "terreintegels", "gebouwen", "tegels schrijven"} <= set(t["stappen"]), t
assert 0 < t["vooraf"] + t["eerste_km"] <= t["totaal"] + 1 and {"tegels", "panden"} == set(t["start"]), t
assert pipeline.status(slug)["stats"]["tijden"] == t
w = json.loads((pipeline.worlds_dir() / slug / "world.json").read_text())
gb = st["gebouwbronnen"]
assert [b["naam"] for b in gb["bronnen"]][0] == "3DBAG" and st["check"]["echte_daken"] > 5, (gb, st["check"])
assert st["buildings"] > 10 and st["ortho_tiles"] > 0, st
assert st["europa"]["orthoMatches"] == 0, "De egaal groene proefluchtfoto mag geen dak kleuren"
assert w["far"] and w["far_ortho"], w["far"]
assert w["built"]["app"] == (config.ROOT / "VERSION").read_text().strip()
meta = json.loads((gf.routes_dir() / slug / "meta.json").read_text())
assert "elevation" in meta and (gf.routes_dir() / slug / "route.orig.gpx").exists(), meta
print("hoogte:", meta["elevation"])
print("OK hele bouw")

# 3D-server: wereld en minimapkaart (zonder internet: geen plaatsnamen, wel wegen en gebouwen)
httpx.Client.__init__ = _init
landcover.sample = _sample
from fastapi.testclient import TestClient
import app3d.server as S3

c = TestClient(S3.app)
assert c.get(f"/worlds/{slug}/world.json").status_code == 200
m = c.get(f"/worlds/{slug}/map2d.json").json()
assert m["roads"] and m["buildings"] and "labels" in m, {k: len(v) for k, v in m.items() if isinstance(v, list)}
print("OK 3D-server en kaart")

# omslagfoto voor het hoofdmenu
import base64


jpg = "data:image/jpeg;base64," + base64.b64encode(cv2.imencode(".jpg", np.zeros((9, 16, 3), np.uint8))[1]).decode()
rij = {r["slug"]: r for r in c.get("/api3d/worlds").json()}
assert rij[slug]["ready"] and rij[slug]["omslag"] is None
assert c.get(f"/api3d/worlds/{slug}/omslag.jpg").status_code == 404
assert c.post(f"/api3d/worlds/{slug}/omslag", json={"data": jpg, "alleen_nieuw": True}).json()["ok"]
assert not c.post(f"/api3d/worlds/{slug}/omslag", json={"data": jpg, "alleen_nieuw": True}).json()["ok"]
assert c.get(f"/api3d/worlds/{slug}/omslag.jpg").content[:2] == b"\xff\xd8"
assert {r["slug"]: r for r in c.get("/api3d/worlds").json()}[slug]["omslag"]
for fout in ("data:image/jpeg;base64,PGgxPg==", "geen foto!"):
    assert c.post(f"/api3d/worlds/{slug}/omslag", json={"data": fout}).status_code == 400
assert c.post("/api3d/worlds/bestaat-niet/omslag", json={"data": jpg}).status_code == 404
print("OK omslagfoto")
