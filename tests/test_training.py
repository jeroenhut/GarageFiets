"""Trainen: workout ontleden, een gebied in kaart brengen en bouwen, ritten ontwerpen, en zo'n rit helemaal uitrijden.
Alles met nagebootste gegevens (tests/nepgebied.py), dus zonder internet. Draaien: python -m tests.test_training"""

import asyncio
import json
import time as klok_echt
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import config, training as T
from app.physics import Bike
from app.workout import parse_zwo
from tests import nepgebied as N

tmp = Path(tempfile.mkdtemp())
config.LOCAL_FILE = tmp / "local.json"
config.save({"library_dir": str(tmp / "lib"), "image_cache": str(tmp / "cache")}, None)
config.save(None, {"athlete": {"ftp": 285, "weight": 76}, "wind": {"enabled": False}})

from app3d import dem as dem_mod, gebied as GB, herhaling, world as world_mod  # noqa: E402

bike = Bike(rider_kg=76, bike_kg=8, cda=0.32, crr=0.004)


# ---- 1. workout
def zwo(stappen):
    return parse_zwo(f"<workout_file><name>t</name><workout>{stappen}</workout></workout_file>")


bl = T.blokken(parse_zwo(N.zwo()))
assert [b.soort for b in bl] == ["inrijden"] + ["interval", "rust"] * 4 + ["interval", "uitrijden"]
assert T.samenvatting(bl) == "5 x 3 min maximaal (VO2max) op 115%, met 4 min rust", T.samenvatting(bl)
bl = T.blokken(
    zwo(
        '<Warmup Duration="600" PowerLow="0.4" PowerHigh="0.7"/>'
        '<IntervalsT Repeat="10" OnDuration="30" OffDuration="30" OnPower="1.25" OffPower="0.5"/>'
        '<SteadyState Duration="300" Power="0.5"/><SteadyState Duration="1200" Power="0.8"/>'
        '<SteadyState Duration="300" Power="0.95"/><Cooldown Duration="300" PowerLow="0.6" PowerHigh="0.4"/>'
    )
)
iv = [b for b in bl if b.soort == "interval"]
assert len(iv) == 2 and iv[0].label == "reeks" and iv[0].duur == 570 and iv[0].kracht == "maximaal", iv
assert iv[1].duur == 1500 and iv[1].kracht == "tempo", iv[1]  # twee harde stappen achter elkaar: één klim
assert T.blokken(zwo('<SteadyState Duration="3600" Power="0.65"/>'))[0].soort == "duur"

# ---- 2. advies: korte blokken naar korte klimmen, lange naar lange
kort, lang = [("Kort", 330, 33)], [("Lang", 9000, 460)]
b1, b20 = T.blokken(parse_zwo(N.zwo("a", 8, 60, 120, 1.25))), T.blokken(parse_zwo(N.zwo("b", 2, 1200, 480, 0.95)))
score = lambda k, b: T.raming(k, b, 285, bike)["score"]
assert score(kort, b1) > score(lang, b1) + 10 and score(lang, b20) > score(kort, b20) + 15
assert "langste klim" in T.raming(kort, b20, 285, bike)["reden"]


# ---- 2b. de top ligt midden op een weg zonder naam en zonder kruising (Dak van Drenthe)
class _Bult:
    fijn, bron = True, "proef"

    def sample(self, lat, lon):
        return 10 + 45 * np.exp(-0.5 * ((np.asarray(lon) - 6.5) * 67300 / 170) ** 2)


_geo = [dict(lat=52.78, lon=6.5 + x / 67300) for x in (-1500, -700, -300, 0, 300, 700, 1500)]
_weg = [dict(type="way", id=1, tags={"highway": "service"}, nodes=list(range(7)), geometry=_geo)]
_G = GB.Graaf.uit_osm(_weg, 52.78, 6.5).hoogtes(_Bult())
assert not GB.zoek_klimmen(_G), "zonder knippen is er geen top"
_G = _G.knikken(_Bult())
_k = GB.zoek_klimmen(_G)
assert len(_k) == 2 and all(38 < k["m"] < 46 and k["L"] < 900 for k in _k), _k
_naam = GB.beschrijf(_G, _k[0], {}, [["Dak van Drenthe", 500, 45, 52.78, 6.5]])["naam"]
assert _naam == "Dak van Drenthe", _naam
assert GB.beschrijf(_G, _k[0], {})["naam"].startswith("Klim naar 5"), "zonder bekende klim: de hoogte"
assert len({g["id"] for g in GB.GEBIEDEN}) == len(GB.GEBIEDEN) >= 27

# twee keer knippen (eerst alle wegen, dan de gekozen wegen) mag geen punt verplaatsen: anders liepen wegen recht door het land
_W = GB.Graaf.uit_osm(N.wegen(), N.GEBIED["lat"], N.GEBIED["lon"]).grootste().hoogtes(N.NepDEM())
_oud = np.array([_W.xy[k] for r in _W.randen for k in r["pts"]])
_A = _W.knikken(N.NepDEM(), 0.4)
_B = _A.deel(set(range(0, len(_A.randen), 2)), set()).hoogtes(N.NepDEM()).knikken(N.NepDEM(), 0.4)
for _g in (_A, _B):
    for _r in _g.randen:
        _p = np.array([_g.xy[k] for k in _r["pts"]])
        assert abs(np.hypot(*np.diff(_p, axis=0).T).sum() - _r["L"]) < 0.5, "een weg is van plek veranderd"

# ---- 3. gebied in kaart
net, rt = GB.in_kaart(N.GEBIED, N.NepDEM(), 285, bike, els=N.wegen())
namen = {k["naam"] for k in net["klimmen"]}
assert {"Noordweg", "Zuidweg", "Kasseiweg", "Oostweg", "Bergweg"} <= namen, namen
wegen = {r["naam"] for r in net["randen"]}
assert not wegen & {"Zandpad", "Privélaan"}, "onverhard of privé hoort niet in het net"
nw = next(k for k in net["klimmen"] if k["naam"] == "Noordweg")
assert abs(nw["m"] - 90) < 6 and 1100 < nw["L"] < 1400, nw
assert net["lengte"] <= net["bouwlengte"] < 1.35 * net["lengte"], "bouwroute gaat te vaak dubbel"
assert all(r["tour"][1] > r["tour"][0] for r in net["randen"]), "elke weg moet in de bouwroute zitten"

# ---- 4. ritten ontwerpen
W = T.Net(net)
bl = T.blokken(parse_zwo(N.zwo()))
ritten = T.ontwerp(W, bl, 285, bike)
assert len(ritten) >= 2
for r in ritten:
    assert len(r["intervallen"]) == 5 and r["klimmen"] >= 3, "te weinig afwisseling"
    assert all(120 <= k["duur"] <= 260 for k in r["intervallen"]), [k["duur"] for k in r["intervallen"]]
    assert all(k["stijging"] > 25 for k in r["intervallen"])
    for (a, _, z, _), (b, s, _, _) in zip(r["stukken"], r["stukken"][1:]):  # alles sluit op elkaar aan
        assert (a == b and abs(z - s) < 0.02) or (W.eind(a) == W.kop(b) and s == 0), "gat in de rit"
    assert r["open"] < 40, "de rit moet eindigen waar hij begint"
# rondes: weinig weg dubbel en weinig omkeren (tot en met 15.4 was ongeveer de helft van een rit dubbel)
assert max(r["nieuw"] for r in ritten) >= 55 and min(r["keren"] for r in ritten) <= 3, [
    (r["nieuw"], r["keren"]) for r in ritten
]
print("rondes ok", [(r["nieuw"], r["keren"], r["open"]) for r in ritten])
assert all(r["glooiend"] for r in T.ontwerp(W, b20, 285, bike)), "geen klim van 20 minuten: dan over glooiende weg"
print("ontwerp ok", [(r["score"], r["klimmen"], [k["duur"] for k in r["intervallen"]]) for r in ritten])

# ---- 5. twee keer over dezelfde weg: één keer tekenen, één hoogte
x = np.r_[np.arange(0, 400, 2.0), np.arange(400, -1, -2.0)]
z = np.where(x > 200, (x - 200) * 0.3, 0.0)
y = np.r_[np.arange(200) * 0.1, 20 - np.arange(201) * 0.1 + 1.5]
om = herhaling.dubbel(x, z)
assert not om[:195].any() and om[210:395].all()
y2 = herhaling.gelijk(x, z, y, om)
assert np.abs(y2[10:190] - y2[::-1][10:190]).max() < 0.05, "zelfde plek moet zelfde hoogte hebben"
assert not herhaling.dubbel(np.arange(0, 900, 2.0), np.zeros(450)).any()
assert (herhaling.gelijk(np.arange(0, 900, 2.0), np.zeros(450), np.zeros(450), None) == 0).all()

# ---- 6. AHN: Nederlandse hoogte, met gaten en een rand zonder gegevens
from app3d.gebouwdata import omreken  # noqa: E402


def ahn_vak(x0, y0):
    if x0 >= 235000:
        raise RuntimeError("buiten het AHN")
    a = np.full((400, 400), 10 + (x0 - 230000) / 100, np.float32)
    a[100:110, 50:60] = 3.4e38  # sloot
    return a


assert len(list(dem_mod.AHN()._vragen(230000, 540000))) == 5
# zo stuurt PDOK het echt: float32, deflate, 'floating point predictor' (3). Zonder GDAL is dat niet te lezen.
from rasterio.io import MemoryFile  # noqa: E402

_proef = np.arange(400 * 400, dtype=np.float32).reshape(400, 400) / 1000
with MemoryFile() as _m:
    with _m.open(
        driver="GTiff", width=400, height=400, count=1, dtype="float32", compress="deflate", predictor=3
    ) as _f:
        _f.write(_proef, 1)
    assert np.array_equal(dem_mod.AHN._lees(_m.read()), _proef)
H = dem_mod.Hoogtemodel(fetch=lambda x, y: np.full((256, 256), 12.0, np.float32), ahn=dem_mod.AHN(fetch=ahn_vak))
lon, lat = omreken(28992, 4326, [230500, 230137, 236500], [540500, 540738, 540500])
h = H.sample(lat, lon)
assert abs(h[0] - 10) < 0.01 and abs(h[1] - 10) < 0.01 and h[2] == 12, h
assert "AHN" in H.bron and H.sample(np.array([47.0]), np.array([9.0]))[0] == 12

# een route die eerst door België gaat, mag het AHN niet uitschakelen (tot en met 15.8 na drie vakken over de grens)
gevraagd = []


def ahn_grens(x0, y0):
    gevraagd.append((x0, y0))
    return np.full((400, 400), 150, np.float32)


G = dem_mod.Hoogtemodel(fetch=lambda x, y: np.full((256, 256), 12.0, np.float32), ahn=dem_mod.AHN(fetch=ahn_grens))
lon, lat = omreken(28992, 4326, [188500, 188500, 188500, 188500, 192500], [302500, 303500, 304500, 305500, 309500])
h = G.sample(lat, lon)
assert (h[:4] == 12).all() and h[4] == 150 and gevraagd == [(192000, 309000)], (h, gevraagd)


# zegt de dienst nee op een vak, dan telt dat na een eerste goed antwoord niet als storing
class Dienst:
    def get(self, url, params):
        return type("R", (), dict(status_code=400, content=b"<ExceptionReport/>"))()


A = dem_mod.AHN()
A.client, A.werkt = Dienst(), 0
assert all(A.cel(190, y) is None for y in range(310, 316)) and A.fouten == 0

# ---- 6b. een groot gebied (15.13): genoeg verschillende weg voor een duurrit van drie uur, en die blijft vlak
_net, _ = GB.in_kaart(N.GROOT, N.NepDEMGroot(), 285, bike, els=N.wegen_groot())
_W = T.Net(_net)
assert 70e3 < _net["lengte"] < 130e3 and len(_net["klimmen"]) >= 4, (_net["lengte"], len(_net["klimmen"]))
_drie = T.ontwerp(_W, [T.Blok("duur", 10800, 0.63, 0)], 285, bike)
for _r in _drie:
    _al = sum(b - a for _, a, b, _ in _r["stukken"])
    _nieuw = sum(_W.lengte(2 * e) for e in {q[0] // 2 for q in _r["stukken"]})
    assert abs(_r["duur"] - 10800) < 1100, _r["duur"]
    assert _nieuw > 0.6 * _al, "een duurrit rijdt te vaak over dezelfde weg"
    # hoogteverschil mag, maar niet steeds dezelfde klim (15.14)
    _keer = Counter(q[0] for q in _r["stukken"])
    _zwaar = lambda b: _W.stijging(b) > 25 and _W.stijging(b) > 0.04 * _W.lengte(b)
    assert max((k for b, k in _keer.items() if _zwaar(b)), default=0) <= 2, "steeds dezelfde klim in een duurrit"
    assert sum((k - 1) * _W.stijging(b) for b, k in _keer.items()) < 0.25 * _r["stijging"]
assert _drie[0]["stijging"] / _drie[0]["lengte"] * 1000 < 20, "een duurrit hoeft niet steeds omhoog"
# de rit op de kaart: dezelfde weg, met veel minder punten
_kaart = GB.rit_kaart(_net, _drie[0]["stukken"])
_p = np.array([q for d in _kaart for q in d["p"]])
_lang = GB.haversine(_p[:-1, 0], _p[:-1, 1], _p[1:, 0], _p[1:, 1])
assert 0.97 < _lang.sum() / _drie[0]["lengte"] < 1.01 and len(_p) < 4000, (_lang.sum(), len(_p))
_tempo = [T.Blok("inrijden", 1200, 0.6, 0), T.Blok("interval", 480, 0.84, 1200, "tempo", 0.84)]
assert T.rustig(_tempo) and not T.rustig([T.Blok("interval", 180, 1.15, 0, "maximaal", 1.15)])
assert T.raming_duur([("Berg", 12000, 900)], 100, T.Blok("duur", 7200, 0.63, 0), 285, bike, 60)["score"] > 85

# ---- 7. de hele keten: klein gebied bouwen, advies vragen, rit bewaren en uitrijden
from app import server as gf  # noqa: E402
from app3d import pipeline, trainen  # noqa: E402

config.write_json(config.library() / "gebieden.json", [{**N.KLEIN, "eigen": True}])
gf.workouts_dir()
(gf.workouts_dir() / "4 x 1 min (test).zwo").write_text(N.zwo("4 x 1 min", 4, 60, 120, 1.3), "utf-8")
slug = GB.aanmaken(N.KLEIN)
GB.voorbereiden(slug, dem=N.NepDEMKlein(), els=N.wegen_klein())
from app3d import builder  # noqa: E402

assert builder.route_van(slug, pipeline, gf.load_route).vast, "de bouwer moet de bouwroute van het gebied nemen"
out = pipeline.worlds_dir() / slug
stats = world_mod.build_world(
    GB.bouw_route(slug),
    out,
    dem=N.NepDEMKlein(),
    elements=N.wegen_klein(),
    use_library=False,
    progress=lambda a, f: None,
)
pipeline.set_status(slug, state="done", pct=100, stats=stats, built=time.time())
w = json.loads((out / "world.json").read_text())
dub = 2 * sum(w["omit"])
n2 = GB.net_van(slug)
assert abs(w["length"] - n2["bouwlengte"]) < 1 and abs(dub - (n2["bouwlengte"] - n2["lengte"])) < 60, dub

from fastapi.testclient import TestClient  # noqa: E402

from app3d.server import app  # noqa: E402

c = TestClient(app)
g = c.get("/api3d/trainen/gebieden").json()["gebieden"]
assert len(g) == len(GB.GEBIEDEN) + 1 and g[-1]["id"] == "klein" and g[-1]["stand"] == "klaar" and g[-1]["gemeten"], g[
    -1
]
assert next(q for q in g if q["id"] == "drenthe-vam")["stand"] == "leeg"
ref = {"source": "file", "id": "4 x 1 min (test).zwo"}
a = c.post("/api3d/trainen/advies", json={"ref": ref}).json()
assert a["gebieden"][0]["id"] == "klein" and a["workout"]["intervallen"] == 4, a["gebieden"][:2]
assert c.post("/api3d/trainen/ritten", json={"ref": ref, "gebied": "drenthe-vam"}).status_code == 409
v = c.post("/api3d/trainen/ritten", json={"ref": ref, "gebied": "klein"}).json()
j = c.post("/api3d/trainen/rit", json={"sleutel": v["sleutel"], "nr": 0}).json()
assert j["stand"] == "klaar"
rij = [r for r in c.get("/api3d/worlds").json() if r["slug"] == j["slug"]]
assert rij[0]["ready"] and rij[0]["rit"] == slug
rw = c.get(f"/worlds/{j['slug']}/world.json").json()
assert rw["tiles"] == w["tiles"] and abs(rw["rit"]["length"] - v["ritten"][0]["lengte"]) < 60
tegel = w["tiles"][0]
naam = f"{tegel['id']}.glb" if isinstance(tegel, dict) and "id" in tegel else None
if naam:
    assert c.get(f"/worlds/{j['slug']}/tiles/{naam}").status_code == 200, "tegels komen uit het gebied"
prof = c.get(f"/api3d/routes/{j['slug']}").json()["profile"]
assert abs(prof["length"] - rw["rit"]["length"]) < 0.01

# Opnieuw meten en bouwen (15.17). Zolang de oude wereld er staat, hoort daar het oude wegennet bij en kun je blijven rijden.
eerste, oud_net = j["slug"], GB.net_van(slug)["gemaakt"]
GB.vergeet_net(slug)
assert GB.gemeten_net(slug) is None and GB.net_van(slug)["gemaakt"] == oud_net, "de oude wereld houdt zijn net"
GB.voorbereiden(slug, dem=N.NepDEMKlein(), els=N.wegen_klein())
assert GB.gemeten_net(slug)["gemaakt"] > oud_net == GB.net_van(slug)["gemaakt"]
assert GB.rit_data(eerste)[2]["length"] > 1000
# de nieuwe wereld komt aan, met het nieuwe net: de oude rit past niet meer, dezelfde training opnieuw kiezen wel
(out / "net.json").write_bytes((GB._map(slug) / "net.json").read_bytes())
try:
    GB.rit_data(eerste)
    raise AssertionError("een rit uit een ouder net mag niet meer")
except FileNotFoundError as e:
    assert "opnieuw gemeten" in str(e)
assert "opnieuw gemeten" in c.get(f"/worlds/{eerste}/world.json").json()["detail"]
assert c.post("/api3d/trainen/rit", json={"sleutel": v["sleutel"], "nr": 0}).status_code == 410, (
    "voorstel uit het oude net"
)
v = c.post("/api3d/trainen/ritten", json={"ref": ref, "gebied": "klein"}).json()
j = c.post("/api3d/trainen/rit", json={"sleutel": v["sleutel"], "nr": 0}).json()
assert j["slug"] == eerste and GB.rit_data(eerste)[0]["net"] == GB.net_van(slug)["gemaakt"], "vervangt de oude rit"
assert c.post("/api3d/trainen/rit", json={"sleutel": v["sleutel"], "nr": 0}).json()["slug"] == eerste, "staat er al"
rw = c.get(f"/worlds/{j['slug']}/world.json").json()


# standaardtrainingen: allemaal bruikbaar, ook zonder blokken of zonder klim die lang genoeg is
from app import standaard  # noqa: E402

lijst = c.get("/gf/api/workouts").json()["workouts"]
std = [w for w in lijst if w["source"] == "standaard"]
assert {w["soort"] for w in std} == set(standaard.SOORTEN) and len(std) >= 18
for w in std:
    bl = T.blokken(standaard.training(w["id"]))
    hard = [b for b in bl if b.soort == "interval"]
    assert bool(hard) == (w["soort"] not in ("Duurtraining", "Herstel") or "tempoblokken" in w["name"]), w["name"]
    assert abs(sum(b.duur for b in bl) - w["duration"]) < 1
ref2 = {"source": "standaard", "id": "duurtraining-1-uur"}
v2 = c.post("/api3d/trainen/ritten", json={"ref": ref2, "gebied": "klein"}).json()["ritten"]
assert v2 and abs(v2[0]["duur"] - 3600) < 400 and not v2[0]["intervallen"] and v2[0]["delen"][0]["soort"] == "duur"
ref3 = {"source": "standaard", "id": "drempel-2-x-20-minuten"}
v3 = c.post("/api3d/trainen/ritten", json={"ref": ref3, "gebied": "klein"}).json()["ritten"]
assert v3 and v3[0]["glooiend"] and [abs(k["duur"] - 1200) < 180 for k in v3[0]["intervallen"]] == [True, True], v3
assert c.post("/api3d/trainen/advies", json={"ref": ref2}).json()["gebieden"][0]["rang"] > 80
plan = T.Plan(standaard.training("duurtraining-1-uur"), v2[0]["delen"])
plan.tik(v2[0]["lengte"] / 2, 1)
assert 1700 < plan.tijd(v2[0]["lengte"] / 2) < 1900 and plan.stand(10, 250)["n"] == 0
# verwijderen: een standaardtraining is terug te halen, een eigen bestand is weg
assert c.delete("/gf/api/workouts/standaard/duurtraining-1-uur").json()["ok"]
j2 = c.get("/gf/api/workouts").json()
assert len(j2["workouts"]) == len(lijst) - 1 and j2["standaard_weg"] == 1
c.post("/gf/api/workouts/standaard")
assert len(c.get("/gf/api/workouts").json()["workouts"]) == len(lijst)
(gf.workouts_dir() / "weg.zwo").write_text(N.zwo("weg", 4, 60, 120, 1.3), "utf-8")
assert c.delete("/gf/api/workouts/file/weg.zwo").json()["ok"] and not (gf.workouts_dir() / "weg.zwo").exists()
assert c.delete("/gf/api/workouts/file/weg.zwo").status_code == 404
assert c.delete("/gf/api/workouts/icu/1").status_code == 400
print("standaard ok", len(std))


# uitrijden in versnelde tijd: elke ronde van de lus telt als een halve seconde
class Klok:
    t = 1000.0


echt_slapen, echte_tijd = asyncio.sleep, time.time
gf.asyncio.sleep = lambda s: echt_slapen(0)
gf.time = type("t", (), dict(perf_counter=staticmethod(lambda: Klok.t), time=staticmethod(lambda: 1.7e9 + Klok.t)))
import app.trainer as trainer_mod  # noqa: E402

trainer_mod.time = gf.time
tik = lambda: setattr(Klok, "t", Klok.t + 0.5)
stap0 = gf.step
gf.step = lambda *q, **k: (tik(), stap0(*q, **k))[1]
rondes, toppen, doel, reserve = {}, [], [], []
with c.websocket_connect(f"/gf/ws/ride/{j['slug']}") as ws:
    ws.send_text(json.dumps({"cmd": "wind", "value": False}))
    ws.send_text(json.dumps({"cmd": "bijsturen", "value": False}))  # eerst zoals gepland
    ws.send_text(json.dumps({"cmd": "workout", "ref": None}))  # mag de training niet uitzetten
    ws.send_text(json.dumps({"cmd": "start"}))
    vorig = None
    for _ in range(20000):
        s = json.loads(ws.receive_text())
        P = (s["workout"] or {}).get("plan")
        if P and P["soort"] == "interval":
            doel.append(s["workout"]["target"])
            reserve.append((s["reserve"]["pct"], s["reserve"].get("na"), s["workout"]["left"]))
        if vorig and P and vorig["soort"] == "interval" and P["soort"] != "interval":
            toppen.append((s["d"], s["ele"]))
        vorig = P
        if s["last_lap"] and s["last_lap"].get("naam"):
            rondes[s["last_lap"]["n"]] = s["last_lap"]
        if s["finished"]:
            break
assert s["finished"], "rit niet uitgereden"
# de energiereserve loopt leeg in een blok, en het scherm voorspelt hem goed (15.18)
eind = next(i for i, q in enumerate(reserve) if q[2] < 2)
halverwege = reserve[eind // 2]
assert halverwege[0] > reserve[eind][0] + 5, (halverwege, reserve[eind])
assert abs(halverwege[1] - reserve[eind][0]) <= 6, (halverwege, reserve[eind])
uit = s["saved"]["reserve"]
assert uit["laagste"] <= min(q[0] for q in reserve) + 1 and uit["boven_ftp_kj"] > 5, uit
blok = [b for b in rw["rit"]["blokken"] if b["soort"] == "interval"]
assert len(rondes) == 4 and len(toppen) == 4, (rondes, toppen)
for q, b, (d, ele) in zip(rondes.values(), blok, toppen):
    assert q["naam"] == b["naam"] and abs(q["time"] - b["duur"]) <= 6, (q, b)
    assert abs(d - b["tot"]) < 12, "interval moet op de top eindigen"
assert min(doel) == max(doel) == round(1.3 * 285), "vermogen blijft staan tot de top"
assert abs(s["elapsed"] - v["ritten"][0]["duur"]) < 0.06 * v["ritten"][0]["duur"], (
    s["elapsed"],
    v["ritten"][0]["duur"],
)
print(
    "rit ok",
    [(q["naam"], q["time"], q["avg_power"], q["kj"]) for q in rondes.values()],
    s["elapsed"],
    v["ritten"][0]["duur"],
)

# bijsturen: wie in de rust veel harder rijdt dan gepland, krijgt een langere weg naar de volgende klim
echte_draad = asyncio.to_thread


async def meteen(f, *q, **k):  # de klok loopt hier honderd keer te snel om op een andere draad te wachten
    return f(*q, **k)


def rijd_mee(sturen):
    af, nieuw, vorig = [], [], None
    with c.websocket_connect(f"/gf/ws/ride/{j['slug']}") as ws:
        for q in (
            {"cmd": "wind", "value": False},
            {"cmd": "sturing", "value": "helling"},
            {"cmd": "bijsturen", "value": sturen},
            {"cmd": "power", "delta": 110},
            {"cmd": "start"},
        ):
            ws.send_text(json.dumps(q))
        for _ in range(20000):
            s = json.loads(ws.receive_text())
            P = (s["workout"] or {}).get("plan")
            if s.get("nieuwe_rit"):
                R = s["nieuwe_rit"]
                i = int(s["d"] / 2)
                nieuw.append(R["tekst"])
                oud = lijn_nu["x"][i : i + 40], lijn_nu["z"][i : i + 40]
                af_ = np.abs(np.array(oud) - [R["rit"][k][i : i + 40] for k in "xz"]).max(0)
                assert af_[:14].max() < 0.02 and af_.max() < 1.5, ("weg voor je wiel verandert", af_.round(2))
                assert R["vanaf"] > s["d"] + 60 and [b["soort"] for b in R["rit"]["blokken"]] == soorten
                lijn_nu.update(R["rit"])
            if vorig and P and vorig["soort"] == "rust" and P["soort"] == "interval":
                af.append(vorig["bezig"] - rust)
            vorig = P
            if s["finished"]:
                break
    assert s["finished"]
    return af, nieuw


gf.asyncio.to_thread = meteen
soorten = [b["soort"] for b in rw["rit"]["blokken"]]
rust = next(b["doel"] for b in rw["rit"]["blokken"] if b["soort"] == "rust")
lijn_nu = dict(rw["rit"])
zonder, geen = rijd_mee(False)
met, wat = rijd_mee(True)
assert not geen and wat, "er is niet bijgestuurd"
assert np.abs(met).mean() < np.abs(zonder).mean(), (zonder, met)
print("bijsturen ok", zonder, met, wat)


# het programma stopt nadat de route is aangepast: daarna rijd je op dezelfde aangepaste route verder (15.18.2)
def open_rit(nr=""):
    return c.websocket_connect(f"/gf/ws/ride/{j['slug']}{nr}")


def stop_programma(rid):
    """Een storing in de ritlus: er wordt niets meer afgerond, net als bij een stroomstoring."""

    def stuk(*q, **k):
        raise RuntimeError("programma gestopt")

    goed, gf.step = gf.step, stuk
    for _ in range(500):
        if rid not in gf.SESSIES:
            break
        klok_echt.sleep(0.02)
    gf.step = goed
    assert rid not in gf.SESSIES, "de rit stopt niet"


with open_rit() as ws:
    for q in (
        {"cmd": "wind", "value": False},
        {"cmd": "sturing", "value": "helling"},
        {"cmd": "power", "delta": 110},
        {"cmd": "start"},
    ):
        ws.send_text(json.dumps(q))
    anders = None
    for _ in range(20000):
        s = json.loads(ws.receive_text())
        anders = s.get("nieuwe_rit") or anders
        if anders and s["d"] > anders["vanaf"] + 40:
            break
    assert anders, "er is niet bijgestuurd"
    rid = s["ride_id"]
    stop_programma(rid)
klad = gf.opname.Recorder.uit_klad(rid)
assert klad.route and gf.kan_verder(klad)
# de rit liep in versnelde tijd nog even door: het klad weet waar hij echt stopte, en over welke route
d0, k0 = klad.samples[-1].dist, klad.stand["plan"]["k"]
_, lijn0, delen0 = GB.uitlijnen(klad.route["rit"])
net0 = klad.route["net"]
klad.route["net"] = net0 + 1
assert not gf.kan_verder(klad), "het gebied is opnieuw gemeten: de wegnummers kloppen niet meer"
klad.route, klad.stand["anders"] = None, True
assert not gf.kan_verder(klad), "klad van een oudere versie"
klad.sluit()
with open_rit() as ws:
    s = json.loads(ws.receive_text())
    assert s["ride_id"] == rid and s["verder"]["herstart"] and not s["running"], s.get("verder")
    R = s["nieuwe_rit"]
    assert -1 < s["d"] - d0 < 80, (s["d"], d0)
    assert s["workout"]["plan"]["soort"] == delen0[k0]["soort"], (s["workout"]["plan"], k0)
    assert R["rit"]["length"] == lijn0["length"] and [b["van"] for b in R["rit"]["blokken"]] == [
        b["van"] for b in delen0
    ]
    assert R["rit"]["length"] != rw["rit"]["length"], "dit is de aangepaste route, niet de geplande"
    ws.send_text(json.dumps({"cmd": "power", "delta": 110}))
    ws.send_text(json.dumps({"cmd": "start"}))
    for _ in range(20000):
        s = json.loads(ws.receive_text())
        if s["finished"]:
            break
    assert s["finished"]
    assert s["saved"]["distance"] > d0
print("aangepaste route hervat ok", round(d0), "m")
gf.asyncio.to_thread, gf.asyncio.sleep = echte_draad, echt_slapen

# opnieuw bouwen, wissen
trainen.weg("klein")
assert not GB._map(slug).exists() and not out.exists()
print("training ok")
